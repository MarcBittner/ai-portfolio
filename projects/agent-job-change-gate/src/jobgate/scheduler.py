"""The existing platform: one night of scheduled jobs and the arithmetic of when each finishes."""

from copy import deepcopy


def hm(text: str) -> int:
    h, m = text.split(":")
    return int(h) * 60 + int(m)


def clock(minutes: int) -> str:
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


def _job(title, team, start, minutes, after=(), deadline=None, idempotent=True, money=False):
    return {
        "title": title,
        "team": team,
        "start": hm(start),
        "minutes": minutes,
        "after": list(after),
        "deadline": hm(deadline) if deadline else None,
        "idempotent": idempotent,
        "money": money,
        "retries": 0,
        "enabled": True,
    }


_JOBS = {
    "fx_rates_load": _job("FX rates load", "finance", "00:30", 15),
    "ledger_extract": _job("ERP ledger extract", "finance", "01:00", 40),
    "warehouse_snapshot": _job("Warehouse snapshot", "data", "01:00", 30),
    "log_archive": _job("Log archive", "platform", "02:00", 25),
    "revenue_recognition": _job(
        "Revenue recognition", "finance", "02:00", 50, ["ledger_extract", "fx_rates_load"]
    ),
    "vendor_payments": _job(
        "Vendor payment run",
        "finance",
        "03:00",
        20,
        ["ledger_extract"],
        idempotent=False,
        money=True,
    ),
    "gl_consolidation": _job(
        "GL consolidation", "finance", "03:00", 60, ["revenue_recognition"], deadline="06:00"
    ),
    "exec_dashboard": _job(
        "Executive dashboard",
        "data",
        "04:30",
        20,
        ["gl_consolidation", "warehouse_snapshot"],
        deadline="07:00",
    ),
}


def seed() -> dict:
    return deepcopy(_JOBS)


def find_cycle(jobs: dict) -> list[str]:
    done: set[str] = set()

    def walk(name, path):
        if name in path:
            return path[path.index(name) :] + [name]
        if name in done:
            return []
        for up in jobs[name]["after"]:
            found = walk(up, path + [name])
            if found:
                return found
        done.add(name)
        return []

    for name in jobs:
        found = walk(name, [])
        if found:
            return found
    return []


def finish_times(jobs: dict) -> dict[str, int | None]:
    """Finish minute per job; None means it never runs (disabled, or waiting on one that is)."""
    out: dict[str, int | None] = {}

    def finish(name):
        if name not in out:
            job = jobs[name]
            ups = [finish(u) for u in job["after"]]
            if not job["enabled"] or any(u is None for u in ups):
                out[name] = None
            else:
                out[name] = max([job["start"], *ups]) + job["minutes"]
        return out[name]

    for name in jobs:
        finish(name)
    return out


def table(jobs: dict) -> list[dict]:
    done = finish_times(jobs)
    rows = []
    for name, job in jobs.items():
        end = done[name]
        rows.append(
            {
                "id": name,
                **{k: job[k] for k in ("title", "team", "after", "retries", "enabled", "money")},
                "idempotent": job["idempotent"],
                "start": clock(job["start"]),
                "finish": clock(end) if end is not None else None,
                "deadline": clock(job["deadline"]) if job["deadline"] else None,
            }
        )
    return rows
