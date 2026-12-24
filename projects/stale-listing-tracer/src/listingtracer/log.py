"""The pipeline log: one JSON object per line. Reads it, checks every field and names each line it cannot use."""
import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime

STATUSES = ("for_sale", "pending", "sold", "off_market")
RESULTS = ("ok", "error", "skipped")
MAX_LINES = 5000
FIELDS = {
    "feed.published": ("ver", "status", "price"),
    "feed.received": ("ver", "status", "price", "msg"),
    "store.checkpoint": ("ver", "status", "price"),
    "store.write": ("ver", "msg"),
    "index.write": ("ver", "msg"),
    "page.evict": ("ver", "msg"),
    "page.fill": ("ver", "ttl_s"),
    "page.hit": ("ver",),
}


@dataclass(slots=True)
class Line:
    t: int
    kind: str
    home: str
    ver: int
    status: str | None = None
    price: float | None = None
    msg: str | None = None
    result: str = "ok"
    ms: int = 0
    ttl_s: int | None = None
    error: str | None = None
    address: str | None = None
    no: int = 0

    def dump(self) -> str:
        svc, op = self.kind.split(".")
        row = {"ts": stamp(self.t), "svc": svc, "op": op, "home": self.home, "ver": self.ver}
        for key in ("status", "price", "msg", "ttl_s", "address"):
            if (value := getattr(self, key)) is not None:
                row[key] = value
        if self.kind == "page.fill":
            row["ms"] = self.ms
        if self.result != "ok":
            row["result"] = self.result
        if self.error:
            row["error"] = self.error
        return json.dumps(row)


def stamp(t: int) -> str:
    return datetime.fromtimestamp(t / 1000, UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def clock(t: int) -> str:
    return stamp(t)[11:19]


def _time(value) -> int:
    try:
        at = datetime.fromisoformat(value)
        at = at.replace(tzinfo=UTC) if at.tzinfo is None else at
        t = round(at.timestamp() * 1000)
    except (TypeError, ValueError, OverflowError):
        t = -1
    # The upper bound leaves room for repairs written after the last line.
    if not 0 <= t < 4_102_444_800_000:
        raise ValueError("ts is not a date and time such as 2026-03-12T08:19:04.120Z")
    return t


def _number(row: dict, key: str, low: float, high: float, whole: bool) -> float:
    value = row.get(key)
    kinds = int if whole else (int, float)
    if isinstance(value, float) and whole and value.is_integer():
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, kinds) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{key} must be a {'whole ' if whole else ''}number from {low} to {high:g}")
    return value


def _text(row: dict, key: str, limit: int) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{key} must be a text of 1 to {limit} characters")
    return value


def _line(raw: str) -> Line:
    try:
        row = json.loads(raw)
    except (ValueError, RecursionError):
        raise ValueError("not JSON") from None
    if not isinstance(row, dict):
        raise ValueError("not a JSON object")  # noqa: TRY004
    kind = f"{str(row.get('svc'))[:30]}.{str(row.get('op'))[:30]}"
    if kind not in FIELDS:
        raise ValueError(f"{kind} is not an operation this tool reads")
    line = Line(_time(row.get("ts")), kind, _text(row, "home", 64), _number(row, "ver", 0, 1e12, True))
    needed = FIELDS[kind]
    if "status" in needed or "status" in row:
        if row.get("status") not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        line.status = row["status"]
    if "price" in needed or "price" in row:
        line.price = _number(row, "price", 0, 1e12, False)
    if "msg" in needed:
        line.msg = _text(row, "msg", 100)
    if "ttl_s" in needed:
        line.ttl_s = _number(row, "ttl_s", 1, 86400, True)
    if "ms" in row and kind == "page.fill":
        line.ms = round(_number(row, "ms", 0, 600_000, False))
    if "address" in row:
        line.address = _text(row, "address", 100)
    if row.get("error") is not None:
        line.error = str(row["error"])[:100]
    if row.get("result", "ok") not in RESULTS:
        raise ValueError(f"result must be one of {', '.join(RESULTS)}")
    line.result = row.get("result", "ok")
    return line


def parse_log(text: str) -> tuple[list[Line], list[dict]]:
    """Lines in time order, each with its line number in the text, and the lines that could not be read."""
    lines, problems = [], []
    for no, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        try:
            line = _line(raw)
        except ValueError as e:
            problems.append({"line": no, "reason": str(e)})
            continue
        line.no = no
        lines.append(line)
    lines.sort(key=lambda x: x.t)
    return lines, problems
