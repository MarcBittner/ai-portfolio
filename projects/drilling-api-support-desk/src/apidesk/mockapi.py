"""The invented drilling data API that the support tickets are about."""
from urllib.parse import parse_qsl, urlsplit

API_KEY = "demo-key"
MAX_LIMIT = 100
PARAMS = ("well_id", "limit", "skip", "sort", "fields", "start_time", "end_time")
T0 = 1_796_000_000
STEP = 10
ROWS = 360
WELLS = {"W-1001": 8200.0, "W-1002": 11450.0, "W-1003": 5600.0}

DICTIONARY = {
    "wits": [
        ("timestamp", "unix seconds, UTC", "When the reading was taken"),
        ("well_id", "text", "Well the reading belongs to"),
        ("bit_depth", "ft", "Measured depth of the bit"),
        ("hole_depth", "ft", "Deepest point drilled so far"),
        ("rop", "ft/h", "Rate of penetration"),
        ("weight_on_bit", "klbf (1 klbf = 1,000 lbf)", "Downward force on the bit"),
        ("hookload", "klbf (1 klbf = 1,000 lbf)", "Total weight hanging from the hook"),
        ("standpipe_pressure", "psi", "Mud pump pressure at the standpipe"),
        ("rpm", "rev/min", "Rotary speed"),
        ("torque", "kft-lbf", "Surface torque"),
    ],
}
FIELDS = tuple(f[0] for f in DICTIONARY["wits"])


def _rows(well: str) -> list[dict]:
    base = WELLS[well]
    seed = int(well[-1])
    out = []
    for i in range(ROWS):
        depth = round(base + i * 0.25 + seed, 2)
        k = (i * 7 + seed * 13) % 23
        out.append({
            "timestamp": T0 + i * STEP, "well_id": well, "bit_depth": depth, "hole_depth": depth,
            "rop": 72 + k, "weight_on_bit": round(18 + k / 5, 1), "hookload": 214 + k, "standpipe_pressure": 3050 + k * 9,
            "rpm": 118 + k % 7, "torque": round(11 + k / 9, 2),
        })
    return out


DATA = {w: _rows(w) for w in WELLS}


def call(url: str, auth: str) -> tuple[int, dict]:
    """GET a path plus query string against the invented API. Returns (status, body)."""
    parts = urlsplit(url.strip())
    q = dict(parse_qsl(parts.query, keep_blank_values=True))
    if auth.strip() != f"API-Key {API_KEY}":
        return 401, {"error": "Not authorised"}
    prefix = "/api/v1/data/"
    dataset = parts.path[len(prefix):] if parts.path.startswith(prefix) else None
    if dataset not in DICTIONARY:
        return 404, {"error": "Unknown dataset"}
    if "well_id" not in q:
        return 400, {"error": "well_id is required"}
    if q["well_id"] not in WELLS:
        return 404, {"error": "Unknown well_id"}
    nums = {}
    for name, default in (("limit", MAX_LIMIT), ("skip", 0), ("start_time", 0), ("end_time", 10**15)):
        try:
            nums[name] = int(q.get(name, default))
        except ValueError:
            return 422, {"error": f"{name} must be a whole number"}
    if not 1 <= nums["limit"] <= MAX_LIMIT:
        return 422, {"error": f"limit must be between 1 and {MAX_LIMIT}"}
    if nums["skip"] < 0:
        return 422, {"error": "skip cannot be negative"}
    fields = [f.strip() for f in q.get("fields", "").split(",") if f.strip()]
    sort = q.get("sort", "timestamp")
    bad = [f for f in [*fields, sort.lstrip("-")] if f not in FIELDS]
    if bad:
        return 422, {"error": "Unknown field: " + ", ".join(bad)}
    rows = [r for r in DATA[q["well_id"]] if nums["start_time"] <= r["timestamp"] <= nums["end_time"]]
    rows.sort(key=lambda r: r[sort.lstrip("-")], reverse=sort.startswith("-"))
    page = rows[nums["skip"]:nums["skip"] + nums["limit"]]
    if fields:
        page = [{f: r[f] for f in fields} for r in page]
    return 200, {"records": page, "count": len(page), "total_matching": len(rows)}
