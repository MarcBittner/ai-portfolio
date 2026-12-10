"""Release gate: compare this crawl's records with the previous release, per source."""

from __future__ import annotations

from .web import HOSTS, company

FIELDS = ["name", "city", "industry", "employees"]
MIN_COVERAGE = 0.9
MIN_FILL = 0.95


def previous_release() -> dict[str, dict]:
    return {r["id"]: r for h in HOSTS for r in (company(h, n) for n in range(h.pages))}


def report(records: list[dict]) -> dict:
    old = previous_release()
    sources = []
    for h in HOSTS:
        mine = [r for r in records if r["source"] == h.name]
        coverage = len(mine) / h.pages
        fill = {f: (sum(1 for r in mine if r.get(f) not in (None, "")) / len(mine) if mine else 0.0) for f in FIELDS}
        compared = [(r[f], old[r["id"]][f]) for r in mine for f in FIELDS if f in r]
        agree = sum(a == b for a, b in compared) / len(compared) if compared else 0.0
        reasons = []
        if coverage < MIN_COVERAGE:
            reasons.append(f"coverage {coverage:.0%}, floor {MIN_COVERAGE:.0%}")
        reasons += [f"{f} filled {v:.0%}, floor {MIN_FILL:.0%}" for f, v in fill.items() if mine and v < MIN_FILL]
        filled = {k: round(v, 2) for k, v in fill.items()}
        sources.append({"host": h.name, "coverage": round(coverage, 2), "fill": filled,
                        "agreement": round(agree, 2), "decision": "hold" if reasons else "publish", "reasons": reasons})
    held = [s["host"] for s in sources if s["decision"] == "hold"]
    return {"sources": sources, "published": len(sources) - len(held), "held": held,
            "note": "A held source keeps serving its previous release."}
