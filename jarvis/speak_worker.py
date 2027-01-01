"""Windows-only local SAPI worker, called as a subprocess."""
import sys

try:
    import pyttsx3
    engine = pyttsx3.init("sapi5")
    engine.setProperty("rate", 178)
    if len(sys.argv) == 4 and sys.argv[1] == "--wav":
        engine.save_to_file(sys.argv[3], sys.argv[2])
    else:
        engine.say(sys.argv[1])
    engine.runAndWait()
except Exception as exc:
    print(exc, file=sys.stderr)
    raise SystemExit(1)
