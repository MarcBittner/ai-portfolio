"""Hash-chained record of every gate run, grouped by SOC 2 criterion."""

import hashlib
import json
from datetime import UTC, datetime

from .rules import CONTROLS, RULES, Finding

GENESIS = "0" * 64


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def record(ledger: list[dict], change: str, files: dict[str, str],
           findings: list[Finding], verdict: str) -> dict:
    controls = {}
    for code in sorted({r.soc2 for r in RULES}):
        hits = [f"{f.rule} {f.address}" for f in findings if f.soc2 == code]
        controls[code] = {"result": "fail" if hits else "pass", "findings": hits}
    entry = {
        "seq": len(ledger) + 1,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "change": change,
        "content_sha256": digest(files),
        "verdict": verdict,
        "personal_data_at_risk": any(f.gdpr for f in findings),
        "controls": controls,
        "prev": ledger[-1]["hash"] if ledger else GENESIS,
    }
    entry["hash"] = digest(entry)
    ledger.append(entry)
    return entry


def verify(ledger: list[dict]) -> tuple[bool, str]:
    prev = GENESIS
    for i, entry in enumerate(ledger, 1):
        body = {k: v for k, v in entry.items() if k != "hash"}
        if entry["seq"] != i or entry["prev"] != prev or digest(body) != entry["hash"]:
            return False, f"record {i} was changed, removed or reordered"
        prev = entry["hash"]
    return True, f"{len(ledger)} records, chain intact"


def summary(ledger: list[dict]) -> list[dict]:
    rows = []
    for code, text in CONTROLS.items():
        results = [e["controls"][code]["result"] for e in ledger]
        rows.append({"control": code, "text": text, "runs": len(results),
                     "passed": results.count("pass"), "failed": results.count("fail")})
    return rows
