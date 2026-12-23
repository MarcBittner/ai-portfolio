"""Merge verified records into one row per drug and indication, across code names and company purchases."""


def owners(deals: list[dict]) -> dict[str, str]:
    bought = {d["acquired"]: d["company"] for d in sorted(deals, key=lambda d: d["published"])}

    def top(name: str) -> str:
        seen = set()
        while name in bought and name not in seen:
            seen.add(name)
            name = bought[name]
        return name

    return {name: top(name) for name in bought}


def groups(records: list[dict]) -> list[list[dict]]:
    merged: list[tuple[set[str], list[dict]]] = []
    for r in records:
        names = {n.lower() for n in [r["drug"], *r["other_names"]]}
        rows = [r]
        for hit in [g for g in merged if g[0] & names]:
            merged.remove(hit)
            names |= hit[0]
            rows += hit[1]
        merged.append((names, rows))
    return [rows for _, rows in merged]


def programs(records: list[dict]) -> list[dict]:
    owner = owners([r for r in records if r["kind"] == "deal"])
    out = []
    for rows in groups([r for r in records if r["kind"] == "program"]):
        rows.sort(key=lambda r: (r["published"], r["document_id"]))
        names = list(dict.fromkeys(n for r in rows for n in [r["drug"], *r["other_names"]]))
        preferred = next((n for n in reversed(names) if n.islower()), names[0])
        for indication in sorted({r["indication"] for r in rows}):
            mine = [r for r in rows if r["indication"] == indication]
            latest = mine[-1]
            out.append({
                "name": preferred,
                "aliases": [n for n in names if n != preferred],
                "sponsor": owner.get(latest["company"], latest["company"]),
                "originator": mine[0]["company"],
                "target": latest["target"],
                "indication": indication,
                "phase": latest["phase"],
                "updated": latest["published"],
                "documents": [r["document_id"] for r in mine],
            })
    return sorted(out, key=lambda p: (p["indication"], -p["phase"], p["name"]))


def changes(before: list[dict], after: list[dict]) -> list[str]:
    from .vocab import PHASES

    old = {(n.lower(), p["indication"]): p for p in before for n in [p["name"], *p["aliases"]]}
    out = []
    for p in after:
        was = next((old[k] for n in [p["name"], *p["aliases"]] if (k := (n.lower(), p["indication"])) in old), None)
        if was is None:
            out.append(f"New: {p['name']} ({p['sponsor']}), {PHASES[p['phase']]}, {p['indication']}")
            continue
        if was["phase"] != p["phase"]:
            out.append(f"{p['name']}: {PHASES[was['phase']]} to {PHASES[p['phase']]}")
        if was["name"] != p["name"]:
            out.append(f"{was['name']} is now called {p['name']}, merged into one program")
        if was["sponsor"] != p["sponsor"]:
            out.append(f"{p['name']}: owner {was['sponsor']} to {p['sponsor']}")
    return out
