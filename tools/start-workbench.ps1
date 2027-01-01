# Start the local suit dashboard in the background, or reuse it if already running.
[CmdletBinding()]
param([switch]$Open,[int]$Port=48046)
$ErrorActionPreference = "Stop"
$root = Split-Path -Path $PSScriptRoot -Parent
$url = "http://localhost:$Port/"
$logs = Join-Path $root 'build/workbench'
New-Item -Path $logs -ItemType Directory -Force | Out-Null
function Test-SuitDashboard {
    try {
        $report = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/workbench" -TimeoutSec 4
        return ($null -ne $report.files)
    } catch {
        return $false
    }
}
if (-not (Test-SuitDashboard)) {
    $exe = (Get-Command python.exe).Source
    $server = Start-Process -FilePath $exe -ArgumentList 'tools/workbench.py','serve','--port',$Port -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs "server-$Port.log") -RedirectStandardError (Join-Path $logs "errors-$Port.log")
    for ($n = 0; $n -lt 25; $n++) {
        if ($server.HasExited) { throw "The dashboard could not start. See build/workbench/errors-$Port.log." }
        if (Test-SuitDashboard) { break }
        Start-Sleep -Milliseconds 200
    }
    if (-not (Test-SuitDashboard)) { throw 'The server did not answer in time.' }
}
Write-Output $url
if ($Open) { Start-Process -FilePath $url }
