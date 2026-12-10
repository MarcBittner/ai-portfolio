"""Endpoint agent (EDR) process events."""

from alertinv.schema import Connector, Event


def parse(raw: dict) -> Event:
    return Event(
        id=raw["event_id"],
        ts=raw["timestamp_ms"] // 1000,
        source="endpoint",
        action="process",
        outcome="success",
        user=raw["user_name"],
        host=raw["device"]["hostname"],
        target=raw["process"]["name"],
    )


def _row(eid: str, ts: int, user: str, host: str, name: str) -> dict:
    return {"event_id": eid, "timestamp_ms": ts * 1000, "user_name": user, "device": {"hostname": host}, "process": {"name": name}}


def sample() -> list[dict]:
    day = 1772582400  # 2026-03-04T00:00:00Z
    return [
        _row("edr-1", day + 29000, "dana", "LT-DANA", "outlook.exe"),
        _row("edr-2", day + 32700, "dana", "LT-DANA", "excel.exe"),
        _row("edr-3", day + 36840, "sam", "LT-SAM", "corp-vpn.exe"),
        _row("edr-4", day + 41960, "lee", "LT-LEE", "corp-vpn.exe"),
    ]


CONNECTOR = Connector("endpoint", "Endpoint agent", "EDR / XDR", "what ran on the person's laptop", parse, sample)
