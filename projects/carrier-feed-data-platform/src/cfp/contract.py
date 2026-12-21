"""Data contract check: map carrier columns to canonical ones, validate each row, quarantine the bad ones."""

from __future__ import annotations

from datetime import datetime


class ContractError(Exception):
    def __init__(self, code: str, detail: dict):
        super().__init__(code)
        self.code = code
        self.detail = detail


def _iso(value: str, fmt: str) -> str | None:
    try:
        return datetime.strptime(value, fmt).strftime("%Y-%m-%d")
    except ValueError:
        return None


def parse(content: str, cfg: dict) -> dict:
    lines = [ln for ln in content.splitlines() if ln.strip()]
    header = lines[0].split(cfg["delimiter"])
    missing = [c for c in cfg["columns"] if c not in header]
    if missing:
        raise ContractError("header_mismatch", {"missing": missing, "unexpected": [h for h in header if h not in cfg["columns"]], "expected": list(cfg["columns"])})
    rules = cfg["contract"]
    clean, bad = [], []
    seen: set[str] = set()
    key = "claim_id" if cfg["kind"] == "claims" else "member_id"
    for n, line in enumerate(lines[1:], start=2):
        cells = dict(zip(header, line.split(cfg["delimiter"]), strict=False))
        row = {canon: cells.get(src, "").strip() for src, canon in cfg["columns"].items()}
        reason = None
        for col in rules["required"]:
            if not row.get(col):
                reason = f"missing {col}"
                break
        if reason is None:
            for col in [c for c in row if c.endswith("date")]:
                if row[col]:
                    iso = _iso(row[col], cfg["date_format"])
                    if iso is None:
                        reason = f"unparseable {col}"
                        break
                    row[col] = iso
        if reason is None and cfg["kind"] == "claims":
            try:
                float(row["billed_amount"])
            except ValueError:
                reason = "billed_amount is not a number"
        if reason is None:
            for col, allowed in rules["enums"].items():
                if row.get(col) and row[col] not in allowed:
                    reason = f"{col} {row[col]!r} not in {allowed}"
        if reason is None and row[key] in seen:
            reason = f"duplicate {key}"
        if reason:
            bad.append({"line": n, "reason": reason})
        else:
            seen.add(row[key])
            clean.append(row)
    total = len(clean) + len(bad)
    return {"rows": total, "clean": clean, "bad": bad, "bad_rate": (len(bad) / total) if total else 0.0}
