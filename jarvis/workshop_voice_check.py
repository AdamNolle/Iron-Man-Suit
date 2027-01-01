"""Synthetic SAPI → local faster-whisper → local workshop command → SAPI WAV check."""
from __future__ import annotations

import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

from jarvis.assistant import process_turn, transcribe

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "jarvis" / "workshop-voice-check"
PHRASES = (
    "Where is Mark forty six H ten?",
    "Status for Mark forty three.",
    "Suit status Mark forty six.",
    "Where is C C zero one?",
)


def synthesize(text: str, path: Path) -> None:
    subprocess.run([sys.executable, "-m", "jarvis.speak_worker", "--wav", str(path), text],
                   cwd=ROOT, check=True, capture_output=True, text=True)


def read_samples(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as handle:
        if handle.getnchannels() != 1 or handle.getsampwidth() != 2 or handle.getframerate() <= 0:
            raise RuntimeError("Synthetic SAPI input is not mono 16-bit PCM WAV.")
        data = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2")
    return data.astype(np.float32) / 32768.0


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    results = []

    def refuse_remote(*_args, **_kwargs):
        raise AssertionError("A local status command attempted an Ollama call.")

    for index, phrase in enumerate(PHRASES, start=1):
        prompt_wav = OUT / f"prompt-{index:02d}.wav"
        reply_wav = OUT / f"reply-{index:02d}.wav"
        synthesize(phrase, prompt_wav)
        recognized = transcribe(read_samples(prompt_wav), "medium.en")
        destination, answer = process_turn(recognized, [], "http://127.0.0.1:11443", "jarvis-suit:latest", "",
                                           chat_fn=refuse_remote)
        if destination != "local" or not answer:
            raise RuntimeError(f"The generated phrase did not resolve locally: {recognized!r}")
        synthesize(answer, reply_wav)
        with wave.open(str(reply_wav), "rb") as handle:
            if handle.getnframes() <= 0 or handle.getsampwidth() != 2:
                raise RuntimeError("SAPI did not produce a valid reply WAV.")
        results.append((recognized, answer))

    for recognized, answer in results:
        print(f"Heard: {recognized}")
        print(f"Local Jarvis: {answer}")
    print(f"All {len(PHRASES)} commands resolved from local workshop JSON; no Ollama request, microphone capture, or playback occurred.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
