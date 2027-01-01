# Local Jarvis voice assistant

Jarvis is a Windows foreground push-to-talk client for the existing Ollama server. Speech recognition uses local `faster-whisper`; Windows SAPI speaks replies locally. There is no always-listening mode, cloud speech service, telemetry, or suit hardware control. Audio capture lasts up to 20 seconds and stops on Enter.

Conversation text for ordinary questions goes to the configured Ollama endpoint. Keep sensitive details out of those prompts.

## Headset and placement

- Use a comfortable open-ear Bluetooth headset with a boom or near-mouth microphone. Keep the speaker clear of the ear opening and the boom outside the helmet/faceplate sweep.
- Route and strain-relieve the headset arm along the collar or ear edge. Keep it removable and clear of hinges and manual releases.
- Pair it using Windows Bluetooth controls and select the headset input/output devices there. No suit wiring is needed. `--device` can select a microphone index or name.
- An optional Bluetooth HID button/keyboard can send Enter to the focused Jarvis console to start and stop capture. This is a foreground toggle; no held-to-record circuit is needed. A keyboard works as the fallback.
- Keep Jarvis independent from faceplate motors, latches, lights, and all other mechanisms.

## Install

From the repository root in PowerShell, create the local environment and install requirements with `uv`:

```powershell
uv venv --python 3.12 build\jarvis\venv
uv pip install --python .\build\jarvis\venv\Scripts\python.exe -r jarvis\requirements.txt
New-Item -ItemType Directory -Force private | Out-Null
if (-not (Test-Path private\jarvis-config.json)) {
  '{"url":"http://127.0.0.1:11443","model":"jarvis-suit:latest"}' | Set-Content -Encoding utf8 private\jarvis-config.json
}
```

The private configuration is created only when it is absent, so an existing local override is preserved. Keep SSH login details in ignored `private/jarvis-ssh.txt`. The wrapper uses the existing SSH auto-login and forwards only loopback Ollama. Neither credentials nor a server address belong in tracked files.

The default local Whisper model is `medium.en`; its weights are cached on this host. If you move to a fresh computer, install dependencies and cache the model while connected before going offline. Recognition is local afterward. Windows SAPI uses installed voices and does not contact a voice service.

## Start and use

The project wrapper starts the foreground client and its temporary SSH tunnel:

```powershell
.\tools\start-jarvis.ps1
```

Press Enter, speak, then press Enter again. Jarvis transcribes locally, sends an ordinary question to Ollama, prints the reply, and speaks it. Ctrl+C stops playback or exits. `/text` switches to typing, `/clear` clears the Ollama conversation held in memory, and `/quit` exits.

For typed input with no speech output:

```powershell
.\tools\start-jarvis.ps1 -TextOnly
```

The local commands below do not go to Ollama and do not enter the Ollama conversation history. Jarvis reads only local part IDs/names, progress states, and grouped plate IDs for these answers. It never returns measurements, notes, geometry, file paths, or host details.

| Command | Result |
| --- | --- |
| `/status 43` | Mark 43-specific progress counts plus the shared Common progress counts |
| `/status 46` | Mark 46-specific progress counts plus the shared Common progress counts |
| `/part C-H10` | Local name, progress state, and plate IDs for that part if it exists |
| `/part 46-H10` | Same lookup for a Mark 46 part |

Voice status commands: “suit status Mark forty three”, “suit status Mark forty six”, and “status for Mark forty three/four six”. For part lookups, say “where is Mark forty six H ten?” or “where is C C zero one?” Progress states are `pending`, `made`, `checked`, and `installed`; parts with no saved progress entry report `pending`. A part ID absent from the current manifest gets a local no-match response. The C1 stage manifest has `46-H10` and common `C-C01`; `C-H10` is a valid ID shape but is not in that manifest. At runtime Jarvis reads `private/Workshop/manifest.json` through the local workshop API, so install the C1 Workshop bundle there before treating these examples as present. Part lookup plate IDs are shown only when the local plate index revision matches the manifest.

For a local no-mic/no-speaker check of these commands against the workshop JSON:

```powershell
.\build\jarvis\venv\Scripts\python.exe -m jarvis.workshop_status "/status 46"
.\build\jarvis\venv\Scripts\python.exe -m jarvis.workshop_status "/part 46-H10"
```

These commands only read part IDs and names from `manifest.json`, states from `progress.json`, and grouped plate IDs from `plates.json`, using the read helpers in `tools/workshop_api.py`. Status counts include all manifest IDs, including non-printable hardware and stock items; they are not print counts. They do not use the workbench HTTP routes or write progress.

## Check the Ollama model

Check the installed alias and its metadata through the temporary SSH tunnel:

```powershell
.\tools\start-jarvis.ps1 -ModelCheck
```

`-InstallModel` creates `jarvis-suit:latest` from an already-installed `gemma3:4b` only if the alias is missing. It does not pull the base model or replace/delete an existing alias. An existing alias is left unchanged and checked.

## Verify without a microphone or audible playback

The offline unit and synthetic audio checks use no real microphone or audible output:

```powershell
.\build\jarvis\venv\Scripts\python.exe -m unittest jarvis.test_assistant -v
.\build\jarvis\venv\Scripts\python.exe -m jarvis.local_audio_check
.\build\jarvis\venv\Scripts\python.exe -m jarvis.workshop_voice_check
```

The workshop voice check uses the real cached faster-whisper model and local workshop JSON for four synthetic status/part questions. It refuses any Ollama call and writes each local answer to a SAPI WAV. Neither synthetic check opens a microphone or plays audio.

For the live Ollama path, run:

```powershell
.\tools\start-jarvis.ps1 -VoiceCheck
```

This writes a synthetic SAPI phrase to a WAV, transcribes it locally, sends only that generated phrase and the Jarvis persona through the existing tunnel, and writes Ollama's reply to another WAV. It opens no microphone and plays neither file. WAVs and the Whisper cache are under ignored `build/jarvis/`.

## Recovery

- **Cannot reach Ollama:** check that the project wrapper can use the existing SSH auto-login and local port 11443 is free. The wrapper closes its tunnel when it exits.
- **Configured model missing:** run `-ModelCheck`; use `-InstallModel` only when the server already has `gemma3:4b`. The wrapper does not download it.
- **No microphone or wrong microphone:** run `.\build\jarvis\venv\Scripts\python.exe -m jarvis.assistant --list-devices`; `--device INDEX_OR_NAME` selects an input when launching the client directly. Typed `-TextOnly` remains available through the wrapper.
- **First voice check is slow or offline:** the selected `faster-whisper` weights may not be cached. Install/cache the model while connected, then rerun. Runtime speech recognition itself is offline.
- **Speech output unavailable:** check the Windows playback device and installed SAPI voices. `-TextOnly` prints replies without starting speech.
- **Stop a stuck response:** Ctrl+C stops local speech or exits the client; the wrapper then closes its temporary SSH tunnel.
