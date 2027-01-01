"""Just enough HL7 v2 to read a schedule feed and write document messages."""
import re
from datetime import UTC, datetime
from zoneinfo import ZoneInfo


class Hl7Error(ValueError):
    pass


def split_messages(text: str) -> list[str]:
    text = re.sub(r"\r\n?", "\n", re.sub(r"[\x0b\x1c]", "", text)).strip().lstrip("\ufeff")
    if not text:
        raise Hl7Error("The feed is empty. Paste HL7 messages that each start with an MSH line.")
    parts = [p.strip() for p in re.split(r"\n(?=MSH)", text)]
    if not parts[0].startswith("MSH"):
        raise Hl7Error("The feed must start with an MSH line. This one starts with: " + parts[0][:40])
    return parts


class Message:
    def __init__(self, raw: str):
        lines = [x.strip() for x in raw.split("\n") if x.strip()]
        head = lines[0]
        if len(head) < 9 or head[8] != head[3]:
            raise Hl7Error("the MSH line does not declare four separators after the field separator")
        self.field, (self.comp, self.rep, self.esc, self.sub) = head[3], head[4:8]
        self.segments: dict[str, list[str]] = {}
        for line in lines:
            cells = line.split(self.field)
            if cells[0] == "MSH":
                cells.insert(1, self.field)
            self.segments.setdefault(cells[0], cells)

    def raw(self, segment: str, field: int) -> str:
        cells = self.segments.get(segment, [])
        return cells[field] if field < len(cells) else ""

    def get(self, segment: str, field: int, component: int = 1) -> str:
        return self._part(self.raw(segment, field).split(self.rep)[0], component)

    def mrn(self, segment: str, field: int) -> str:
        """The repetition typed MR, else the first one."""
        reps = self.raw(segment, field).split(self.rep)
        return self._part(next((r for r in reps if self._part(r, 5) == "MR"), reps[0]), 1)

    def _part(self, text: str, component: int) -> str:
        parts = text.split(self.comp)
        return self._unescape(parts[component - 1]).strip() if component <= len(parts) else ""

    def _unescape(self, text: str) -> str:
        known = {"F": self.field, "S": self.comp, "R": self.rep, "E": self.esc, "T": self.sub, ".br": "\n"}
        e = re.escape(self.esc)
        return re.sub(e + r"([FSRET]|\.br)" + e, lambda m: known[m[1]], text)


def escape(text: str) -> str:
    table = {"\\": "\\E\\", "|": "\\F\\", "^": "\\S\\", "~": "\\R\\", "&": "\\T\\", "\n": "\\.br\\", "\r": ""}
    return "".join(table.get(ch, ch) for ch in text)


def parse_time(text: str, zone: str) -> datetime:
    m = re.fullmatch(r"(\d{12})(\d{2})?(?:\.\d+)?([+-]\d{4})?", text)
    if not m:
        raise Hl7Error(f'"{text[:30]}" is not a date and time such as 202701110930')
    try:
        when = datetime.strptime(m[1] + (m[2] or "00"), "%Y%m%d%H%M%S")
        if m[3]:
            return datetime.strptime(when.strftime("%Y%m%d%H%M%S") + m[3], "%Y%m%d%H%M%S%z").astimezone(UTC)
        return when.replace(tzinfo=ZoneInfo(zone)).astimezone(UTC)
    except (ValueError, OverflowError) as e:
        raise Hl7Error(f'"{text[:30]}" is not a real date and time') from e
