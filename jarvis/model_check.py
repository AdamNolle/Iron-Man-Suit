"""Read-only consistency check for the local Jarvis Ollama alias."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlsplit

from jarvis.assistant import DEFAULT_URL, load_config

ROOT = Path(__file__).resolve().parent.parent


def json_request(url: str, payload: dict[str, Any] | None = None, timeout: float = 15) -> dict[str, Any]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"},
        method="GET" if payload is None else "POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def check_model(base_url: str, model: str) -> dict[str, Any]:
    """Check only loopback Ollama metadata; never mutate server model state."""
    base_url = base_url.rstrip("/")
    parsed = urlsplit(base_url)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Jarvis model check only permits the local HTTP loopback tunnel.")
    if parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment:
        raise ValueError("Use a plain loopback Ollama base URL without credentials or extra paths.")
    tags = json_request(f"{base_url}/api/tags")
    names = {item.get("name") for item in tags.get("models", []) if isinstance(item, dict)}
    if model not in names:
        raise ValueError(f"Configured model {model!r} is not present in Ollama /api/tags.")
    info = json_request(f"{base_url}/api/show", {"name": model})
    details = info.get("details") or {}
    if not isinstance(details, dict):
        raise ValueError("Ollama returned invalid model details.")
    system_text = str(info.get("system", "")).casefold()
    has_identity = "j.a.r.v.i.s." in system_text or "jarvis" in system_text
    has_both_suits = "mark 43" in system_text and "mark 46" in system_text
    has_mechanical_boundary = any(word in system_text for word in ("actuator", "mechanical", "mechanism"))
    return {
        "model": model,
        "family": details.get("family"),
        "parameter_size": details.get("parameter_size"),
        "quantization_level": details.get("quantization_level"),
        "has_system_prompt": bool(system_text.strip()),
        "has_modelfile": bool(str(info.get("modelfile", "")).strip()),
        "persona_consistent": has_identity and has_both_suits and has_mechanical_boundary,
    }


def install_if_missing(base_url: str, model: str, source: str = "gemma3:4b") -> bool:
    """Create only a missing alias from a model already on the server.

    Existing aliases are never touched. The function never pulls a source model.
    Return True only when it created the alias.
    """
    base_url = base_url.rstrip("/")
    parsed = urlsplit(base_url)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Jarvis model setup only permits the local HTTP loopback tunnel.")
    names = {item.get("name") for item in json_request(f"{base_url}/api/tags").get("models", [])
             if isinstance(item, dict)}
    if model in names:
        return False
    if source not in names:
        raise ValueError(f"Source model {source!r} is not installed; no download was attempted.")
    system = (ROOT / "jarvis" / "persona.txt").read_text(encoding="utf-8").strip()
    result = json_request(f"{base_url}/api/create", {"model": model, "from": source,
                           "system": system, "stream": False}, timeout=1800)
    if result.get("status") != "success":
        raise ValueError("Ollama did not confirm model creation.")
    if model not in {item.get("name") for item in json_request(f"{base_url}/api/tags").get("models", [])
                     if isinstance(item, dict)}:
        raise ValueError("Ollama reported success but the new alias is absent from /api/tags.")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    config = load_config()
    parser.add_argument("--url", default=config.get("url", DEFAULT_URL), help="loopback Ollama URL")
    parser.add_argument("--model", default=config.get("model") or "jarvis-suit:latest", help="installed model alias")
    parser.add_argument("--install-if-missing", action="store_true",
                        help="create this alias from an already-installed gemma3:4b only when absent")
    args = parser.parse_args(argv)
    if not args.model:
        parser.error("set a model in private/jarvis-config.json or pass --model")
    if config.get("model") and config["model"] != args.model:
        print("Jarvis model check failed: model selection does not match private/jarvis-config.json.")
        return 2
    try:
        if args.install_if_missing:
            created = install_if_missing(args.url, args.model)
            print("Created missing alias from the installed base model." if created else
                  "Alias already exists; left it unchanged.")
        result = check_model(args.url, args.model)
    except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
        print(f"Jarvis model check failed: {exc}")
        return 2
    print(f"Read-only Ollama check passed: {result['model']}")
    for key in ("family", "parameter_size", "quantization_level"):
        if result[key]:
            print(f"  {key.replace('_', ' ')}: {result[key]}")
    print(f"  server system prompt present: {'yes' if result['has_system_prompt'] else 'no'}")
    print(f"  Modelfile metadata present: {'yes' if result['has_modelfile'] else 'no'}")
    print(f"  Jarvis / both suit marks / mechanical boundary present: {'yes' if result['persona_consistent'] else 'no'}")
    if not result["persona_consistent"]:
        print("  Model prompt needs review against jarvis/persona.txt; no model was changed.")
        return 2
    print("  No model was pulled, created, modified, or deleted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
