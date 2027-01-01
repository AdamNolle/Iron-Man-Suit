# Opens one loopback tunnel for the duration of this client. The login stays in private/.
[CmdletBinding()]
param(
    [switch]$TextOnly,
    [switch]$Check,
    [switch]$VoiceCheck,
    [switch]$ModelCheck,
    [switch]$InstallModel,
    [string]$SshTarget,
    [string]$Python
)
$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $PSScriptRoot
Push-Location $projectDir
$tunnel = $null
try {
    if (@([bool]$Check, [bool]$VoiceCheck, [bool]$ModelCheck, [bool]$InstallModel).Where({ $_ }).Count -gt 1) {
        throw 'Choose only one of -Check, -VoiceCheck, -ModelCheck, or -InstallModel.'
    }
    if ($VoiceCheck -and $TextOnly) { throw '-VoiceCheck already performs a quiet synthetic voice-path check.' }
    if (($ModelCheck -or $InstallModel) -and $TextOnly) { throw 'Model setup/check does not start the interactive client.' }
    if (-not $SshTarget) {
        $SshTarget = (Get-Content -LiteralPath 'private/jarvis-ssh.txt' -Raw).Trim()
    }
    if ($SshTarget -notmatch '^[a-zA-Z0-9_][a-zA-Z0-9_.@-]*$') {
        throw 'Use an SSH alias or user@host in private/jarvis-ssh.txt.'
    }
    if (-not $Python) {
        $Python = 'build/jarvis/venv/Scripts/python.exe'
        if (-not (Test-Path -LiteralPath $Python)) { $Python = 'python.exe' }
    }
    $port = 11443
    $baseUrl = "http://127.0.0.1:$port"
    $model = 'jarvis-suit:latest'
    $requiredModel = if ($InstallModel) { 'gemma3:4b' } else { $model }
    $arguments = @('-N', '-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8',
        '-o', 'ExitOnForwardFailure=yes', '-o', 'ServerAliveInterval=30',
        '-L', "127.0.0.1:${port}:127.0.0.1:11434", $SshTarget)
    $tunnel = Start-Process -FilePath ssh.exe -ArgumentList $arguments -PassThru -WindowStyle Hidden
    $models = $null
    for ($i = 0; $i -lt 32; $i++) {
        if ($tunnel.HasExited) { throw 'SSH failed to start. Check the SSH alias, key and local port 11443.' }
        try {
            $models = (Invoke-RestMethod -Uri "$baseUrl/api/tags" -TimeoutSec 3).models.name
            if ($models) { break }
        } catch { Start-Sleep -Milliseconds 250 }
    }
    if ($tunnel.HasExited -or ($requiredModel -notin $models)) {
        if ($InstallModel) { throw 'The installed gemma3:4b base model is unavailable; no download was attempted.' }
        throw 'The suit model is unavailable through SSH. Check the workstation connection and Ollama model list.'
    }
    if ($InstallModel) {
        & $Python -m jarvis.model_check --url $baseUrl --model $model --install-if-missing
        if ($LASTEXITCODE -ne 0) { throw 'The safe model setup/check failed.' }
    } elseif ($ModelCheck) {
        & $Python -m jarvis.model_check --url $baseUrl --model $model
        if ($LASTEXITCODE -ne 0) { throw 'The read-only model consistency check failed.' }
    } elseif ($VoiceCheck) {
        & $Python -m jarvis.local_audio_check --url $baseUrl --model $model
        if ($LASTEXITCODE -ne 0) { throw 'The synthetic voice-path check failed.' }
    } elseif ($Check) {
        $body = @{model=$model; stream=$false; messages=@(@{role='user'; content='Identify yourself in one sentence and state what suit functions you control.'})} | ConvertTo-Json -Depth 4
        $reply = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/chat" -Body $body -ContentType 'application/json' -TimeoutSec 120
        if (-not $reply.message.content) { throw 'Ollama sent an empty reply.' }
        Write-Output $reply.message.content
    } else {
        $clientArgs = @('-m', 'jarvis.assistant', '--url', $baseUrl, '--model', $model)
        if ($TextOnly) { $clientArgs += @('--text', '--no-speech') }
        & $Python @clientArgs
        if ($LASTEXITCODE -ne 0) { throw 'The voice client exited with an error.' }
    }
} finally {
    if ($tunnel -and -not $tunnel.HasExited) { $tunnel.Kill() }
    Pop-Location
}
