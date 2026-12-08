"""The one guided day and its alert lists, built once."""

from functools import lru_cache

from gwdetect import engine, logs


@lru_cache(maxsize=1)
def day() -> dict:
    return logs.build()


@lru_cache(maxsize=1)
def by_id() -> dict[str, dict]:
    return {e["id"]: e for e in day()["events"]}


@lru_cache(maxsize=2)
def alerts(version: int) -> list[dict]:
    return engine.run_all(day()["events"], version)


def find(alert_id: str) -> dict | None:
    for v in (1, 2):
        for a in alerts(v):
            if a["id"] == alert_id:
                return a
    return None


def label(alert: dict, events: dict[str, dict]) -> dict:
    incs = [events[i].get("inc") for i in alert["evidence"] if i in events]
    for prefix, kind in (("A", "attack"), ("D", "decoy")):
        hit = next((i for i in incs if i and i.startswith(prefix)), None)
        if hit:
            return {"kind": kind, "incident": hit}
    return {"kind": "noise", "incident": None}
