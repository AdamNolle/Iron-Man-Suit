"""Foreground push-to-talk and text client for a local Ollama server."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from jarvis.workshop_status import local_answer as workshop_local_answer

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "private" / "jarvis-config.json"
PROMPT_PATH = Path(__file__).with_name("persona.txt")
DEFAULT_URL = "http://127.0.0.1:11443"
_TRANSCRIBERS: dict[str, Any] = {}


def load_config() -> dict[str, Any]:
    data: dict[str, Any] = {}
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        pass
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Jarvis config could not be read ({exc}); using defaults.", file=sys.stderr)
    data["url"] = os.environ.get("JARVIS_OLLAMA_URL", data.get("url", DEFAULT_URL)).rstrip("/")
    data["model"] = os.environ.get("JARVIS_MODEL", data.get("model", ""))
    return data


def request_json(url: str, payload: dict[str, Any] | None = None, timeout: float = 20) -> dict[str, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def discover_models(base_url: str, timeout: float = 5) -> list[str]:
    data = request_json(f"{base_url}/api/tags", timeout=timeout)
    return [item["name"] for item in data.get("models", []) if item.get("name")]


def chat(base_url: str, model: str, messages: list[dict[str, str]], system_prompt: str) -> str:
    full = [{"role": "system", "content": system_prompt}, *messages]
    data = request_json(f"{base_url}/api/chat", {
        "model": model, "messages": full, "stream": False,
        "options": {"temperature": 0.65},
    }, timeout=180)
    return data["message"]["content"].strip()


def transcribe(audio: Any, model_name: str) -> str:
    """Run local faster-whisper; the model is cached locally after first download."""
    # Recognition is local only; runtime will not fetch model files.
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError("Speech input needs faster-whisper. Run: python -m pip install -r jarvis/requirements.txt") from exc
    if model_name not in _TRANSCRIBERS:
        _TRANSCRIBERS[model_name] = WhisperModel(model_name, device="cpu", compute_type="int8")
    model = _TRANSCRIBERS[model_name]
    segments, _ = model.transcribe(audio, language=None, vad_filter=True, beam_size=3)
    return " ".join(segment.text.strip() for segment in segments).strip()


def record_once(device: str | int | None = None) -> Any:
    """Capture one short utterance, stopped with Enter. No background capture."""
    if os.name != "nt":
        raise RuntimeError("The built-in push-to-talk recorder currently requires Windows.")
    try:
        import msvcrt
        import numpy as np
        import sounddevice as sd
    except ImportError as exc:
        raise RuntimeError("Microphone input needs sounddevice and numpy. Run: python -m pip install -r jarvis/requirements.txt") from exc

    print("Press Enter to start. Speak, then press Enter again to stop (20-second maximum).")
    while msvcrt.getwch() != "\r":
        pass
    chunks: list[Any] = []
    try:
        with sd.InputStream(device=device, samplerate=16000, channels=1, dtype="float32", blocksize=1600,
                            callback=lambda indata, frames, timing, status: chunks.append(indata.copy())):
            print("Listening only while this capture is active. Press Enter to stop.")
            started = time.monotonic()
            while time.monotonic() - started < 20:
                if msvcrt.kbhit() and msvcrt.getwch() == "\r":
                    break
                time.sleep(0.04)
            else:
                print("Capture reached its 20-second limit.")
    except Exception as exc:
        raise RuntimeError(f"Could not record from the default microphone: {exc}") from exc
    if not chunks:
        raise RuntimeError("No microphone audio was captured.")
    return np.concatenate(chunks, axis=0).reshape(-1)


def speak(text: str, enabled: bool = True) -> None:
    if not enabled or not text:
        return
    # A child process keeps Windows SAPI isolated. Ctrl+C stops speech promptly.
    proc = subprocess.Popen([sys.executable, "-m", "jarvis.speak_worker", text],
                            cwd=ROOT, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    try:
        code = proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
        print("Speech stopped.")
        return
    if code:
        detail = (proc.stderr.read() if proc.stderr else "").strip()
        print(f"Local speech playback unavailable ({detail or 'SAPI error'}).", file=sys.stderr)


def process_turn(user_text: str, messages: list[dict[str, str]], base_url: str, model: str,
                 system_prompt: str, chat_fn: Any = None, local_fn: Any = None) -> tuple[str, str]:
    """Route workshop lookups locally; only ordinary conversation reaches Ollama."""
    local_fn = local_fn or workshop_local_answer
    try:
        local_response = local_fn(user_text)
    except Exception:
        # Keep even local-data failures on-device and avoid leaking exception paths.
        if user_text.strip().lower().startswith(("/status", "/part", "suit status", "suit part")):
            return "local", "The local workshop status is unavailable. Try again after checking the local workshop data."
        return "local", "The local workshop lookup is unavailable. Try again after checking the local workshop data."
    if local_response is not None:
        return "local", local_response
    messages.append({"role": "user", "content": user_text})
    try:
        answer = (chat_fn or chat)(base_url, model, messages, system_prompt)
    except Exception:
        messages.pop()
        raise
    messages.append({"role": "assistant", "content": answer})
    return "remote", answer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local-first Jarvis voice/text assistant")
    parser.add_argument("--url", help="Ollama base URL; default is local SSH-forward port 11443")
    parser.add_argument("--model", help="Ollama model name; discovered from /api/tags when omitted")
    parser.add_argument("--text", action="store_true", help="use typed input instead of microphone")
    parser.add_argument("--no-speech", action="store_true", help="print replies without local speech output")
    parser.add_argument("--stt-model", default="medium.en", help="local faster-whisper model (default: medium.en)")
    parser.add_argument("--device", help="microphone device index or name; default Windows input")
    parser.add_argument("--list-devices", action="store_true", help="list available audio devices and exit")
    args = parser.parse_args(argv)
    if args.list_devices:
        try:
            import sounddevice as sd
            for index, device in enumerate(sd.query_devices()):
                print(f"{index}: {device['name']} (inputs {device['max_input_channels']}, outputs {device['max_output_channels']})")
            return 0
        except Exception as exc:
            print(f"Audio device listing unavailable: {exc}", file=sys.stderr)
            return 2
    device: str | int | None = args.device
    if device is not None and device.isdecimal():
        device = int(device)
    config = load_config()
    base_url = (args.url or config["url"]).rstrip("/")
    model = args.model or config.get("model")
    try:
        models = discover_models(base_url)
    except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Cannot reach Ollama at {base_url}: {exc}\nCheck the server and SSH tunnel, then retry.", file=sys.stderr)
        return 2
    if not models:
        print("Ollama replied, but /api/tags returned no installed models.", file=sys.stderr)
        return 2
    if model and model not in models:
        print(f"Configured model '{model}' is not listed by Ollama. Available: {', '.join(models)}", file=sys.stderr)
        return 2
    if not model:
        model = models[0]
        print(f"Using discovered Ollama model: {model}")
    system_prompt = PROMPT_PATH.read_text(encoding="utf-8").strip()
    print(f"Jarvis connected to {base_url} with {model}. Type /quit to exit, /clear to reset, /text to switch input.")
    messages: list[dict[str, str]] = []
    text_mode = args.text
    while True:
        try:
            if text_mode:
                user_text = input("You> ").strip()
                if user_text == "/text":
                    text_mode = False
                    continue
            else:
                try:
                    audio = record_once(device=device)
                    user_text = transcribe(audio, args.stt_model)
                except Exception as exc:
                    print(f"Voice input unavailable: {exc}\nSwitching to typed input.", file=sys.stderr)
                    text_mode = True
                    continue
                if not user_text:
                    print("I didn't catch that. Try again or type /text.")
                    continue
                print(f"You> {user_text}")
            if user_text.lower() in {"/quit", "/exit"}:
                break
            if user_text == "/clear":
                messages.clear()
                print("Conversation cleared.")
                continue
            if user_text == "/text":
                text_mode = True
                continue
            try:
                destination, answer = process_turn(user_text, messages, base_url, model, system_prompt)
            except Exception as exc:
                print(f"Ollama request failed: {exc}\nCheck the tunnel, then try again.", file=sys.stderr)
                continue
            print(f"Jarvis> {answer}")
            speak(answer, enabled=not args.no_speech)
        except (EOFError, KeyboardInterrupt):
            print("\nJarvis stopped.")
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
