"""Upgrade-wave planner for a hosted learning platform. Every site, team and rule here is made up."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

UTC = ZoneInfo("UTC")
RELEASE = "5.2"
MIN_PG = 15
LIMITS = {"error_pct": 1.0, "p95_ms": 1500, "cron_backlog_min": 15}
TEAMS = {"Wellington": "Pacific/Auckland", "London": "Europe/London", "Denver": "America/Denver"}
REGIONS = {
    "ap-southeast-2": ("Pacific/Auckland", "Wellington", ["Harbour", "Kauri", "Tui", "Southern", "Rimu"]),
    "eu-west-2": ("Europe/London", "London", ["Thames", "Pennine", "Clyde", "Severn", "Mersey"]),
    "us-east-1": ("America/New_York", "Denver", ["Hudson", "Summit", "Prairie", "Cedar", "Lakeview"]),
}
KINDS = ["Health Trust", "Council", "College", "Logistics", "Retail Group", "Fire Service", "Utilities", "Academy"]


def _sites() -> list[dict]:
    out = []
    for r, (region, (tz, team, names)) in enumerate(REGIONS.items()):
        for i in range(14):
            n = r * 14 + i
            kind = KINDS[(i * 3 + r) % len(KINDS)]
            name = f"{names[i % len(names)]} {kind}"
            exams = ["2027-02-08", "2027-02-19"] if kind in ("College", "Academy") else None
            out.append({
                "id": f"site-{n + 101}", "name": name, "region": region, "tz": tz, "home": team,
                "users": 300 + (n * 937) % 14000, "db_gb": 4 + (n * 53) % 180,
                "pg": 13 if n % 13 == 6 else (16 if n % 3 else 15),
                "tier": "premium" if n % 5 == 2 else "standard",
                "custom": n % 7 == 3, "blackout": exams,
            })
    return out


SITES = _sites()


def minutes(site: dict) -> int:
    return 20 + site["db_gb"] // 2


def working(team: str, begin: datetime, end: datetime) -> bool:
    tz = ZoneInfo(TEAMS[team])
    a, b = begin.astimezone(tz), end.astimezone(tz)
    return a.date() == b.date() and a.weekday() < 5 and a.time() >= time(8) and b.time() <= time(18)


def window(site: dict, day: date, start_hour: int, follow_sun: bool) -> dict:
    local = datetime.combine(day, time(start_hour), ZoneInfo(site["tz"]))
    begin = local.astimezone(UTC)
    end = begin + timedelta(minutes=minutes(site))
    awake = [t for t in TEAMS if working(t, begin, end)]
    team = awake[0] if follow_sun and awake else site["home"]
    lt = begin.astimezone(ZoneInfo(TEAMS[team]))
    return {"id": site["id"], "name": site["name"], "region": site["region"], "tier": site["tier"],
            "pg": site["pg"], "custom": site["custom"], "users": site["users"], "minutes": minutes(site),
            "local": f"{local:%a %d %b %H:%M}", "utc": f"{begin:%Y-%m-%dT%H:%MZ}",
            "team": team, "team_time": f"{lt:%a %H:%M}", "out_of_hours": team not in awake}


def _blacked_out(site: dict, day: date) -> bool:
    b = site["blackout"]
    return bool(b) and b[0] <= day.isoformat() <= b[1]


def _next_change_day(day: date) -> date:
    day += timedelta(days=1)
    while day.weekday() > 3:  # no changes Friday to Sunday
        day += timedelta(days=1)
    return day


def plan(start: date = date(2027, 2, 1), start_hour: int = 22, per_night: int = 6,
         canary: int = 3, follow_sun: bool = True) -> dict:
    while start.weekday() > 3:
        start += timedelta(days=1)
    blocked = [{"id": s["id"], "name": s["name"], "pg": s["pg"],
                "why": f"PostgreSQL {s['pg']}; release {RELEASE} needs {MIN_PG} or newer. Upgrade the database first."}
               for s in SITES if s["pg"] < MIN_PG]
    queue = sorted((s for s in SITES if s["pg"] >= MIN_PG),
                   key=lambda s: (s["custom"], s["tier"] == "premium", s["users"]))
    firsts: list[dict] = []
    for s in queue:
        if len(firsts) < canary and not s["custom"] and s["tier"] == "standard" and not _blacked_out(s, start) \
                and (s["region"] not in {f["region"] for f in firsts} or len(firsts) >= len(REGIONS)):
            firsts.append(s)
    queue = [s for s in queue if s not in firsts]
    waves = [(start, firsts)]
    day = _next_change_day(_next_change_day(start))  # one full day of soak after the canary
    while queue:
        tonight = [s for s in queue if not _blacked_out(s, day)][:per_night]
        if tonight:
            waves.append((day, tonight))
            queue = [s for s in queue if s not in tonight]
        day = _next_change_day(day)
    out = []
    for n, (d, sites) in enumerate(waves, 1):
        out.append({"n": n, "date": d.isoformat(), "day": f"{d:%a %d %b}", "canary": n == 1,
                    "sites": sorted((window(s, d, start_hour, follow_sun) for s in sites), key=lambda w: w["utc"])})

    def ooh(sun: bool) -> int:
        return sum(w["minutes"] for d, sites in waves for s in sites
                   for w in [window(s, d, start_hour, sun)] if w["out_of_hours"])

    return {"release": RELEASE, "waves": out, "blocked": blocked,
            "totals": {"sites": len(SITES), "planned": len(SITES) - len(blocked), "nights": len(out),
                       "last": out[-1]["day"], "out_of_hours_min": ooh(follow_sun), "home_team_only_min": ooh(False)}}


def gate(p: dict, n: int, error_pct: float, p95_ms: int, cron_backlog_min: int) -> dict:
    seen = {"error_pct": error_pct, "p95_ms": p95_ms, "cron_backlog_min": cron_backlog_min}
    names = {"error_pct": "HTTP error rate %", "p95_ms": "p95 page time ms", "cron_backlog_min": "cron backlog min"}
    breaches = [f"{names[k]} is {v:g}, limit {LIMITS[k]:g}" for k, v in seen.items() if v > LIMITS[k]]
    later = len(p["waves"]) - n
    if not breaches:
        return {"decision": "go", "breaches": [], "held_waves": 0, "rollback": [],
                "next": f"Wave {n + 1} may start." if later else "That was the last wave."}
    steps = [f"{s['id']} {s['name']}: maintenance page on, restore the pre-upgrade database snapshot, "
             f"set the Argo CD targetRevision back, run the login, course and cron checks, maintenance page off."
             for s in p["waves"][n - 1]["sites"]]
    return {"decision": "hold", "breaches": breaches, "held_waves": later, "rollback": steps,
            "next": f"Later waves held: {later}. They stay held until someone releases them."}


def export(wave: dict, kind: str) -> str:
    if kind == "actions":
        rows = "".join(f"          - {{site: {s['id']}, region: {s['region']}, start_utc: \"{s['utc']}\"}}\n"
                       for s in wave["sites"])
        return (f"# GitHub Actions job for wave {wave['n']} ({wave['day']}). Made-up sites.\n"
                "jobs:\n  upgrade:\n    runs-on: ubuntu-latest\n    strategy:\n      fail-fast: true\n"
                "      max-parallel: 3\n      matrix:\n        include:\n" + rows +
                "    steps:\n      - run: ./upgrade-site.sh ${{ matrix.site }} ${{ matrix.region }}\n")
    rows = "".join(f"          - site: {s['id']}\n            region: {s['region']}\n" for s in wave["sites"])
    return (f"# Argo CD ApplicationSet for wave {wave['n']} ({wave['day']}). Made-up sites.\n"
            "apiVersion: argoproj.io/v1alpha1\nkind: ApplicationSet\nmetadata:\n"
            f"  name: upgrade-wave-{wave['n']}\nspec:\n  generators:\n    - list:\n        elements:\n" + rows +
            "  template:\n    metadata:\n      name: '{{site}}'\n    spec:\n      project: hosting\n"
            "      source:\n        repoURL: https://example.com/hosting/charts.git\n        path: site\n"
            f"        targetRevision: release-{RELEASE}\n        helm:\n          valueFiles: ['values/{{{{site}}}}.yaml']\n"
            "      destination:\n        name: '{{region}}'\n        namespace: '{{site}}'\n")
