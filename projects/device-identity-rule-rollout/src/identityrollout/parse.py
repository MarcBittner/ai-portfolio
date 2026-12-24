"""Turn pasted CSV into events, or into a list of what is wrong and on which line."""
import csv
import io
import re
from datetime import datetime

from .records import Event

COLUMNS = ["event", "at", "partner", "kind", "imei", "read", "old_imei", "result", "amount"]
KINDS = ("intake", "test", "repair", "certificate", "credit", "refused", "scrap")
READS = ("electronic", "label", "typed")
MAX_EVENTS = 3000


class BadLog(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__(errors[0])
        self.errors = errors


def _row(row: dict[str, str]) -> tuple[Event | None, str]:
    def get(k):
        return (row.get(k) or "").strip()

    if row.get(None):
        return None, "there are more values than columns"
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", get("event")):
        return None, "event needs 1 to 40 letters, digits, - or _"
    try:
        at = datetime.fromisoformat(get("at"))
    except ValueError:
        return None, f"at is not a date and time like 2026-11-09T14:30: {get('at')[:40]!r}"
    if at.tzinfo:
        return None, "at must be without a time zone, all in one zone"
    if not get("partner") or len(get("partner")) > 60:
        return None, "partner needs 1 to 60 characters"
    kind, read = get("kind").lower(), get("read").lower() or "electronic"
    if kind not in KINDS:
        return None, f"kind must be one of {', '.join(KINDS)}, not {kind[:30]!r}"
    if read not in READS:
        return None, f"read must be one of {', '.join(READS)}, not {read[:30]!r}"
    imei, old = (re.sub(r"[ -]", "", get(k)) for k in ("imei", "old_imei"))
    for name, value in (("imei", imei), ("old_imei", old)):
        if (value or name == "imei") and not re.fullmatch(r"[0-9]{14,16}", value):
            return None, f"{name} needs 14 to 16 digits, not {value[:30]!r}"
    if kind == "repair" and (not old or old == imei):
        return None, "a repair needs old_imei, the board taken out, different from imei"
    result = get("result").lower()
    if kind == "test" and result not in ("pass", "fail"):
        return None, "a test needs result pass or fail"
    amount = 0.0
    if kind in ("credit", "refused"):
        if not re.fullmatch(r"\d{1,7}(\.\d{1,2})?", get("amount")):
            return None, "a credit or refused credit needs an amount like 120 or 120.50"
        amount = float(get("amount"))
    return Event(get("event"), at.isoformat(timespec="minutes"), get("partner"), kind, imei, read,
                 old if kind == "repair" else None, result if kind == "test" else "", amount), ""


def parse_events(text: str) -> list[Event]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff").strip()))
    try:
        header = [h.strip().lower() for h in reader.fieldnames or []]
    except csv.Error as exc:
        raise BadLog([f"This is not readable as CSV: {exc}"]) from None
    if not header:
        raise BadLog(["The log is empty. Paste CSV with a header line."])
    missing = [c for c in COLUMNS[:5] if c not in header]
    if missing:
        raise BadLog([f"The header line lacks {', '.join(missing)}. It needs: {','.join(COLUMNS)}"])
    reader.fieldnames = header
    events, errors, seen = [], [], set()
    try:
        for row in reader:
            if len(events) >= MAX_EVENTS:
                errors.append(f"The log has more than {MAX_EVENTS} events. Paste a shorter period.")
                break
            ev, wrong = _row(row)
            if ev and ev.id in seen:
                ev, wrong = None, f"event {ev.id} appears twice"
            if ev:
                seen.add(ev.id)
                events.append(ev)
            else:
                errors.append(f"Line {reader.line_num}: {wrong}.")
                if len(errors) >= 8:
                    errors.append("More lines may be wrong. Only the first 8 are listed.")
                    break
    except csv.Error as exc:
        errors.append(f"Line {reader.line_num}: not readable as CSV: {exc}")
    if errors:
        raise BadLog(errors)
    if not events:
        raise BadLog(["There is a header line but no event below it."])
    return events
