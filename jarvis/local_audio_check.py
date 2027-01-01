"""Silent synthetic STT-to-Ollama-to-SAPI-WAV check (stub by default)."""
import json
import argparse
import subprocess
import sys
import threading
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from jarvis.assistant import chat, transcribe
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "jarvis"


class Stub(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        body = {"message": {"role": "assistant", "content": "Hello. Local systems are ready."}}
        encoded = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, *_args):
        pass


def make_wav(text: str, path: Path) -> None:
    subprocess.run([sys.executable, "-m", "jarvis.speak_worker", "--wav", str(path), text],
                   cwd=ROOT, check=True, capture_output=True, text=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="Ollama base URL; omit to use a local stub server")
    parser.add_argument("--model", default="jarvis-suit:latest")
    parser.add_argument("--stt-model", default="medium.en")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    user_wav, reply_wav = OUT / "jarvis-voice-check-input.wav", OUT / "jarvis-voice-check-response.wav"
    phrase = "Jarvis, identify yourself and describe your permitted role."
    make_wav(phrase, user_wav)
    with wave.open(str(user_wav), "rb") as wav:
        if wav.getsampwidth() != 2 or wav.getnchannels() != 1:
            raise RuntimeError("SAPI sample was not mono 16-bit PCM WAV.")
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    heard = transcribe(samples, args.stt_model)
    if not heard:
        raise RuntimeError("Offline speech recognition returned no text for the generated test phrase.")
    if args.url:
        base_url = args.url.rstrip("/")
        model = args.model
        system_prompt = (ROOT / "jarvis" / "persona.txt").read_text(encoding="utf-8").strip()
        print(f"Using configured Ollama endpoint and model {model} for a synthetic test phrase.")
    else:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base_url, model, system_prompt = f"http://127.0.0.1:{server.server_port}", "stub", "Be concise."
    try:
        reply = chat(base_url, model, [{"role": "user", "content": heard}], system_prompt)
    finally:
        if not args.url:
            server.shutdown()
            server.server_close()
            thread.join()
    if not reply:
        raise RuntimeError("Ollama returned an empty response.")
    make_wav(reply, reply_wav)
    print(f"Recognized synthetic SAPI speech: {heard}")
    print(f"Jarvis reply synthesized to WAV: {reply_wav}")
    print("No microphone was opened and neither WAV was played.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
