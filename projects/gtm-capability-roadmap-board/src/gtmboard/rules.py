QUARTERS = ["Q1", "Q2", "Q3"]


def score(r: dict) -> float:
    """Expected yearly value ($K) plus $40K per point of strategic fit, per story point."""
    return round((r["value"] * r["confidence"] + 40 * r["strategic"]) / r["points"], 1)


def roadmap(requests: list[dict], capacity: int, pins: dict[str, str]) -> list[dict]:
    """Pinned work is placed first, then SOX work, then by score; what does not fit is deferred."""
    left = {q: capacity for q in QUARTERS}
    order = sorted(requests, key=lambda r: (r["id"] not in pins, not r["sox"], -score(r), r["id"]))
    placed = {}
    for r in order:
        if r["id"] in pins:
            quarter = pins[r["id"]]
        else:
            quarter = next((q for q in QUARTERS if left[q] >= r["points"]), "Deferred")
        if quarter in left:
            left[quarter] -= r["points"]
        placed[r["id"]] = quarter
    ranked = sorted(requests, key=lambda r: ((QUARTERS + ["Deferred"]).index(placed[r["id"]]),
                                             not r["sox"], -score(r), r["id"]))
    return [{**r, "score": score(r), "quarter": placed[r["id"]], "rank": i + 1, "pinned": r["id"] in pins,
             "build": "Configure standard feature" if r["standard"] else "Needs custom build"}
            for i, r in enumerate(ranked)]


def used(rows: list[dict]) -> dict[str, int]:
    return {q: sum(r["points"] for r in rows if r["quarter"] == q) for q in QUARTERS}


def moved(before: list[dict], after: list[dict]) -> list[str]:
    was = {r["id"]: r["quarter"] for r in before}
    return [f"{r['id']} {r['title']}: {was[r['id']]} to {r['quarter']}" for r in after if was[r["id"]] != r["quarter"]]


def release_blockers(spec: dict, sox: bool, requester_team: str) -> list[str]:
    out = []
    if not spec.get("approved"):
        out.append("Acceptance criteria are not approved")
    results = spec.get("results", [])
    failed = sum(1 for x in results if x == "fail")
    untested = sum(1 for x in results if not x)
    if failed:
        out.append(f"{failed} criterion failed UAT")
    if untested:
        out.append(f"{untested} criterion not tested")
    if not spec.get("tester"):
        out.append("No UAT tester named")
    elif sox and spec["tester"] == requester_team:
        out.append("SOX: the tester must not be from the requesting team")
    if not spec.get("trained"):
        out.append("Training and release note not done")
    return out


def brief(rows: list[dict], capacity: int, reasons: dict[str, str]) -> str:
    out = [f"# GTM capability list for Business Technology ({capacity} points a quarter)", ""]
    for quarter in QUARTERS + ["Deferred"]:
        out.append(f"## {quarter}")
        for r in (x for x in rows if x["quarter"] == quarter):
            note = " SOX." if r["sox"] else ""
            if r["pinned"]:
                note += f" Placed by GTM: {reasons[r['id']]}"
            out.append(f"{r['rank']}. {r['title']} ({r['team']}, {r['system']}, {r['points']} pts, "
                       f"${round(r['value'] * r['confidence'])}K expected a year). {r['build']}.{note}")
        out.append("")
    return "\n".join(out)
