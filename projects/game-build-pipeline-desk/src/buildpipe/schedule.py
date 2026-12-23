"""One night's full rebuild of every title and platform, scheduled onto build agents."""

from .catalog import TITLES
from .pipeline import stage_minutes

START_HOUR = 20
DEADLINE_MINUTES = 11 * 60
AGENT_MONTHLY = {"build": 640, "mac": 520}
CACHE_MONTHLY = 210


def job_minutes(title: str, platform: str, first_of_title: bool, cache: bool, incremental: bool) -> int:
    compile_ = stage_minutes("Compile", platform) * (0.45 if incremental else 1)
    # A full rebuild cooks three times the assets of one change. The first platform of a title fills the cache.
    cook = stage_minutes("Cook assets", platform) * (0.35 if cache and not first_of_title else 1)
    rest = sum(stage_minutes(s, platform)
               for s in ("Validate", "Package", "Platform checks", "Store artifact", "Distribute"))
    return round(compile_ + cook * 3 + rest)


def plan(build_agents: int, mac_agents: int, cache: bool, incremental: bool) -> dict:
    free = {"build": [0] * build_agents, "mac": [0] * mac_agents}
    cooked: set[str] = set()
    jobs = [(t, p) for t, platforms in TITLES.items() for p in platforms]
    rows = []
    for title, platform in jobs:
        pool = "mac" if platform == "iOS" else "build"
        agent = min(range(len(free[pool])), key=free[pool].__getitem__)
        start = free[pool][agent]
        minutes = job_minutes(title, platform, title not in cooked, cache, incremental)
        free[pool][agent] = start + minutes
        cooked.add(title)
        rows.append({"title": title, "platform": platform, "agent": f"{pool}-{agent + 1}",
                     "start": start, "minutes": minutes})
    finish = max(r["start"] + r["minutes"] for r in rows)
    return {
        "jobs": rows,
        "finish_minutes": finish,
        "finish_clock": f"{(START_HOUR + finish // 60) % 24:02d}:{finish % 60:02d}",
        "on_time": finish <= DEADLINE_MINUTES,
        "longest_wait": max(r["start"] for r in rows),
        "agent_hours": round(sum(r["minutes"] for r in rows) / 60, 1),
        "monthly_cost": build_agents * AGENT_MONTHLY["build"] + mac_agents * AGENT_MONTHLY["mac"]
        + (CACHE_MONTHLY if cache else 0),
    }
