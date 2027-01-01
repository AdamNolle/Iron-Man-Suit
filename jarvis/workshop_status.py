"""Read-only, local-only suit progress commands for Jarvis."""
from __future__ import annotations

import argparse
import re
from typing import Any

VALID_STATES = ("pending", "made", "checked", "installed")
STATUS_WORDS = {
    "43": "43", "forty three": "43", "forty-three": "43",
    "46": "46", "forty six": "46", "forty-six": "46",
}
PART_ID = re.compile(r"(?:C|43|46)-[A-Z0-9]+(?:-[LR])?\Z", re.IGNORECASE)


def _workshop_api():
    # Import only the API's read helpers. Jarvis never uses its HTTP routes or writer.
    from tools import workshop_api
    return workshop_api


def _state(progress: Any, part_id: str) -> str:
    if not isinstance(progress, dict):
        return "pending"
    entries = progress.get("parts", {})
    if not isinstance(entries, dict):
        return "pending"
    entry = entries.get(part_id, {})
    if not isinstance(entry, dict):
        return "pending"
    state = entry.get("state")
    return state if state in VALID_STATES else "pending"


def _parse_status(text: str) -> tuple[bool, str | None]:
    cleaned = text.strip().lower().strip(" .!?\t")
    if cleaned.startswith("/status"):
        match = re.fullmatch(r"/status\s+(43|46)", cleaned)
        return True, match.group(1) if match else None
    mark = r"(43|46|forty\s+three|forty-three|forty\s+six|forty-six)"
    match = re.fullmatch(rf"(?:please\s+)?suit\s+status\s+mark\s+{mark}", cleaned)
    if match:
        return True, STATUS_WORDS[match.group(1)]
    match = re.fullmatch(rf"(?:please\s+)?status\s+for\s+(?:mark\s+)?{mark}", cleaned)
    if match:
        return True, STATUS_WORDS[match.group(1)]
    if cleaned.startswith("/status ") or cleaned == "/status":
        return True, None
    return False, None


def _spoken_part_id(value: str) -> str | None:
    token = value.strip().strip(" .,!?:;").upper()
    if PART_ID.fullmatch(token):
        return token
    mark_match = re.fullmatch(r"MARK\s*(43|46)\s*[- ]?\s*([A-Z]+)\s*(\d+)(?:[- ]*([LR]))?", token)
    if mark_match:
        return f"{mark_match.group(1)}-{mark_match.group(2)}{mark_match.group(3)}" + (
            f"-{mark_match.group(4)}" if mark_match.group(4) else "")
    compact_mark = re.fullmatch(r"(43|46)([A-Z]+)\s*(\d+)(?:[- ]*([LR]))?", token)
    if compact_mark:
        return f"{compact_mark.group(1)}-{compact_mark.group(2)}{compact_mark.group(3)}" + (
            f"-{compact_mark.group(4)}" if compact_mark.group(4) else "")
    common_number = re.fullmatch(r"CC[- ]?(\d+)(?:[- ]*([LR]))?", token)
    if common_number:
        return f"C-C{common_number.group(1).zfill(2)}" + (
            f"-{common_number.group(2)}" if common_number.group(2) else "")
    # Accept common STT spacing while keeping the same ID grammar.
    match = re.fullmatch(r"(C|43|46)[\s-]+([A-Z]+)\s*(\d+)(?:[\s-]*([LR]))?", token)
    if match:
        return f"{match.group(1)}-{match.group(2)}{match.group(3)}" + (f"-{match.group(4)}" if match.group(4) else "")
    return None


def _parse_part(text: str) -> tuple[bool, str | None]:
    cleaned = text.strip().strip(" .!?,:;")
    if re.match(r"^/part(?:\s|$)", cleaned, re.IGNORECASE):
        value = cleaned[5:].strip()
    elif re.match(r"^(?:suit\s+)?part(?:\s|$)", cleaned, re.IGNORECASE):
        value = re.sub(r"^(?:suit\s+)?part\s*", "", cleaned, count=1, flags=re.IGNORECASE)
    elif re.match(r"^where\s+is\s+", cleaned, re.IGNORECASE):
        value = re.sub(r"^where\s+is\s+", "", cleaned, count=1, flags=re.IGNORECASE)
    else:
        return False, None
    return True, _spoken_part_id(value)


def status_answer(mark: str, api: Any = None) -> str:
    api = api or _workshop_api()
    mark = str(mark)
    if mark not in {"43", "46"}:
        raise ValueError("Mark must be 43 or 46.")
    records = api.records()
    progress = api.load("progress.json", {"parts": {}})
    specific_prefix = f"{mark}-"
    specific = [part_id for part_id in records if part_id.startswith(specific_prefix)]
    common = [part_id for part_id in records if part_id.startswith("C-")]

    def tally(ids: list[str]) -> dict[str, int]:
        counts = {state: 0 for state in VALID_STATES}
        for part_id in ids:
            counts[_state(progress, part_id)] += 1
        return counts

    def phrase(label: str, ids: list[str]) -> str:
        counts = tally(ids)
        details = ", ".join(f"{state} {counts[state]}" for state in VALID_STATES)
        return f"{label}: {len(ids)} parts ({details})."

    return f"{phrase(f'Mark {mark}', specific)} {phrase('Shared Common', common)}"


def part_answer(part_id: str, api: Any = None) -> str:
    api = api or _workshop_api()
    part_id = part_id.upper()
    if not PART_ID.fullmatch(part_id):
        raise ValueError("Part IDs look like C-H10 or 46-H10.")
    record = api.records().get(part_id)
    if not isinstance(record, dict):
        return f"I could not find part {part_id} in the local workshop manifest."
    # Whitelist the only manifest field sent to speech or text output.
    name = record.get("name")
    name = name if isinstance(name, str) else "Unnamed part"
    progress = api.load("progress.json", {"parts": {}})
    state = _state(progress, part_id)
    plate_ids = []
    manifest_revision = (api.load("manifest.json", {}) or {}).get("revision")
    plate_manifest = api.load("plates.json", {}) or {}
    if manifest_revision and plate_manifest.get("manifestRevision") == manifest_revision:
        for plate_id, plate in api.plate_index().items():
            if not isinstance(plate, dict):
                continue
            placed_parts = plate.get("parts", [])
            if isinstance(placed_parts, list) and any(
                isinstance(item, dict) and item.get("id") == part_id for item in placed_parts
            ):
                plate_ids.append(str(plate_id))
        plate_text = ", ".join(sorted(set(plate_ids))) if plate_ids else "none listed"
    else:
        plate_text = "temporarily unavailable while the local plate index is refreshed"
    return f"{part_id}, {name}. Progress: {state}. Print plates: {plate_text}."


def local_answer(text: str, api: Any = None) -> str | None:
    """Return a local answer for a recognized command, or None for normal chat."""
    is_status, mark = _parse_status(text)
    if is_status:
        if mark is None:
            return "Use /status 43 or /status 46. Spoken form: suit status Mark forty three or Mark forty six."
        return status_answer(mark, api)
    is_part, part_id = _parse_part(text)
    if is_part:
        if part_id is None:
            return "Use /part followed by a part ID, for example /part C-H10 or /part 46-H10."
        return part_answer(part_id, api)
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="+", help="local /status or /part command")
    args = parser.parse_args(argv)
    answer = local_answer(" ".join(args.command))
    if answer is None:
        print("Use /status 43, /status 46, or /part PART-ID.")
        return 2
    print(answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
