from statistics import median

NIGHT_START, NIGHT_END = 22, 7


def is_night(hour: int) -> bool:
    return hour >= NIGHT_START or hour < NIGHT_END


def delivery(deploys: list[dict]) -> dict:
    restores = [d["restore_minutes"] for d in deploys if d["restore_minutes"] is not None]
    return {"deploys_per_week": round(len(deploys) / 4, 1),
            "lead_hours": round(median(d["lead_hours"] for d in deploys), 1) if deploys else 0,
            "failure_percent": round(100 * len(restores) / len(deploys)) if deploys else 0,
            "restore_minutes": round(median(restores)) if restores else 0}


def load(engineers: list[dict], pages: list[dict], rotation: list[str]) -> list[dict]:
    out = []
    for e in engineers:
        mine = [p for p in pages if p["engineer"] == e["id"]]
        out.append({"id": e["id"], "name": e["name"], "pages": len(mine),
                    "night_pages": sum(is_night(p["hour"]) for p in mine),
                    "no_action_pages": sum(not p["actionable"] for p in mine),
                    "weeks_ahead": rotation.count(e["id"])})
    return sorted(out, key=lambda r: (-r["night_pages"], -r["pages"], r["name"]))


def rotation_warnings(rotation: list[str], rows: list[dict]) -> list[str]:
    names = {r["id"]: r["name"] for r in rows}
    out = []
    total = sum(r["night_pages"] for r in rows)
    for r in rows:
        weeks = [i + 1 for i, e in enumerate(rotation) if e == r["id"]]
        if weeks and total and r["night_pages"] * 2 > total:
            out.append(f"{r['name']} took {r['night_pages']} of {total} night pages and is primary again in "
                       f"week{'s' if len(weeks) > 1 else ''} {' and '.join(map(str, weeks))}")
    for i in range(1, len(rotation)):
        if rotation[i] == rotation[i - 1]:
            out.append(f"{names.get(rotation[i], rotation[i])} is primary two weeks in a row (weeks {i} and {i + 1})")
    return out
