"""One visitor's run, turned into what the page shows. Nothing is kept between requests."""

from functools import cache

from .correlate import correlate, impact
from .network import HUTS, SITES, build, cable_name, link_name
from .simulate import simulate

FIRST_CUT = "S27"


def score():
    return _score()


@cache
def _score():
    """Cuts every cable section once and asks the correlation, which sees only the alarm lines and the records."""
    inv = build()
    out = {"cuts": len(inv.sections), "alone": 0, "tied": 0, "wrong": 0}
    for sid in inv.sections:
        causes = correlate(simulate(inv, sid), inv)["causes"]
        things = causes[0]["things"] if causes else []
        if ("cable", sid) not in things:
            out["wrong"] += 1
        else:
            out["alone" if len(things) == 1 else "tied"] += 1
    return out


def _name(inv, thing):
    kind, key = thing
    if kind == "cable":
        return f"cable section {cable_name(inv, key)}"
    return f"a port or card on the {link_name(inv.links[key])} router connection"


def map_data():
    inv = build()
    return {
        "sites": [{"name": n, "x": x, "y": y, "hut": False} for n, x, y in SITES] + [{"name": n, "x": x, "y": y, "hut": True} for n, x, y in HUTS],
        "cables": [{"id": s, "a": a, "b": b, "name": cable_name(inv, s), "connections": sum(s in x.sections for x in inv.links.values())} for s, (a, b) in inv.sections.items()],
    }


def _ticket(inv, cause):
    down, spare = impact(cause["links"], inv)
    return {
        "things": [_name(inv, t) for t in cause["things"]],
        "cables": [k for kind, k in cause["things"] if kind == "cable"],
        "ends": [[inv.links[x].a, inv.links[x].b] for x in sorted(cause["links"])],
        "alarms": len(cause["alarms"]),
        "connections": len(cause["links"]),
        "down": [{"customer": c.customer, "line": f"{c.a} – {c.z}"} for c in down],
        "spare": [{"customer": c.customer, "line": f"{c.a} – {c.z}"} for c in spare],
    }


def run(cut: str, drop: str | None = None):
    full = build()
    lines = simulate(full, cut)
    inv = full.without(drop) if drop else full
    result = correlate(lines, inv)
    causes = result["causes"]
    on_cut = [x for x in full.links.values() if cut in x.sections]
    out = {
        "cut": {"id": cut, "name": cable_name(full, cut)},
        "alarms": len(lines),
        "ticket": _ticket(inv, causes[0]) if causes else None,
        "second": [_ticket(inv, c) for c in causes[1:]],
        "unexplained": [{"line": a.line, "why": a.why} for a in result["unexplained"]],
        "lines": lines,
        "records": [{"id": x.id, "name": link_name(x), "carries_cut": x in on_cut} for x in sorted(full.links.values(), key=lambda x: (x not in on_cut, x.a, x.b, x.id))],
        "removed": None,
        "score": score(),
    }
    if drop:
        before = correlate(lines, full)
        main = before["causes"][0]
        down, _ = impact(main["links"], full)
        named = {t for c in before["causes"] for t in c["things"]}
        for ticket, cause in zip(out["second"], causes[1:], strict=True):
            ticket["false"] = not named.intersection(cause["things"])
        now = {c["customer"] for c in out["ticket"]["down"]} if causes else set()
        out["removed"] = {
            "name": link_name(full.links[drop]),
            "explained_before": len(main["alarms"]),
            "down_before": len(down),
            "missed": [c.customer for c in down if c.customer not in now],
            "no_longer_fit": sum(a.why.startswith(("the records", "by these")) for a in result["unexplained"]),
        }
    return out
