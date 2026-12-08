"""Simulated legacy policy system: fixed-width records, HTTP 200 with error text, slow batch window, expiring token."""
from dataclasses import dataclass

POLICIES = {
    "POL-1001": ("JANE ROE", "20250131", "ACTIVE"),
    "POL-2002": ("SAM LEE", "20240615", "ACTIVE"),
    "POL-3003": ("AVA CHO", "20231101", "LAPSED"),
}
FAULTS = ("none", "date_format", "soft_error", "slow", "auth_expired")


@dataclass
class Response:
    status: int
    body: str
    latency_ms: int


def call(op: str, policy_id: str, fault: str, attempt: int, token_ok: bool) -> Response:
    if fault == "auth_expired" and not token_ok:
        return Response(401, "UNAUTHORIZED token expired", 40)
    if fault == "slow":
        return Response(200, _record(policy_id, False), 3500)
    if fault == "soft_error" and attempt == 1:
        return Response(200, "ERR07 POLICY LOCKED BY NIGHTLY BATCH", 120)
    if policy_id not in POLICIES:
        return Response(404, "NOT FOUND", 30)
    if op == "pay":
        return Response(200, f"OK PAID {policy_id}", 90)
    return Response(200, _record(policy_id, fault == "date_format"), 90)


def _record(pid: str, dmy_date: bool) -> str:
    if pid not in POLICIES:
        return "ERR04 NO SUCH POLICY"
    name, eff, st = POLICIES[pid]
    return f"{pid:<10}{name:<20}{eff[6:] + eff[4:6] + eff[:4] if dmy_date else eff}{st:<8}"


def parse_record(body: str, date_format: str) -> dict:
    from datetime import datetime

    eff = body[30:38].strip()
    datetime.strptime(eff, date_format)
    return {"policy_id": body[:10].strip(), "holder": body[10:30].strip(), "effective": eff,
            "status": body[38:46].strip()}
