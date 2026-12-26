"""Decides which findings survive once the interviewer's own words and the survey's own list are taken out."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from .coder import Reason
from .stats import Share, bar, newcombe, share, z_for

FIRST, SECOND = "interview_first", "survey_first"


@dataclass(frozen=True)
class Settings:
    floor: float = 0.05
    correct: bool = True
    topic: str = ""


PLANNED = Settings()


@dataclass(frozen=True)
class Row:
    """One interview."""
    person: str
    panel: str
    order: str
    weight: float
    topic: str
    groups: dict[str, str]
    ticked: set[str]
    origin: dict[str, str]  # reason -> "own" or "prompted"
    follow_ups: int
    words: int


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def _new(rows, rid, own_only):
    """1 when the reason came up in the interview and the survey answer does not show it."""
    for r in rows:
        origin = r.origin.get(rid)
        hit = origin is not None and (origin == "own" or not own_only) and rid not in r.ticked
        yield r.person, r.weight, int(hit)


def _view(e: Share | None, floor: float) -> dict:
    if e is None:
        return {"p": None, "lo": None, "hi": None, "n": 0, "people": 0, "pass": False}
    return {"p": e.p, "lo": e.lo, "hi": e.hi, "n": e.n, "people": e.people, "pass": e.lo >= floor}


def _judge(reason: Reason, rows: list[Row], floor: float, z: float) -> dict:
    first = [r for r in rows if r.order == FIRST]
    second = [r for r in rows if r.order == SECOND]
    names = sorted({r.panel for r in rows})
    est = {"all": share(_new(rows, reason.id, False), z), "own": share(_new(rows, reason.id, True), z),
           "first": share(_new(first, reason.id, True), z)}
    steps = {k: _view(e, floor) for k, e in est.items()}
    panel_est = {p: share(_new([r for r in first if r.panel == p], reason.id, True), z) for p in names}
    panels = [{"name": p, **_view(e, floor)} for p, e in panel_est.items()]

    plain = z_for(1)
    a = share(_new(first, reason.id, True), plain)
    b = share(_new(second, reason.id, True), plain)
    order = None
    if a and b:
        lo, hi = newcombe(b.p, b.lo, b.hi, a.p, a.lo, a.hi)
        order = {"interview_first": a.p, "survey_first": b.p, "d": b.p - a.p, "lo": lo, "hi": hi}

    passing = [p["name"] for p in panels if p["pass"]]
    failing = [p["name"] for p in panels if not p["pass"]]

    def clearly_above(high, low):
        x, y = (share(_new([r for r in first if r.panel == n], reason.id, True), plain) for n in (high, low))
        return bool(x and y) and newcombe(x.p, x.lo, x.hi, y.p, y.lo, y.hi)[0] > 0
    clear_panel_gap = bool(passing and failing) and all(clearly_above(p, f) for p in passing for f in failing)

    # "The survey has it" needs people who raise it and also tick it, not only few who leave it unticked.
    raised = share([(r.person, r.weight, int(reason.id in r.origin)) for r in rows], z)
    both = share([(r.person, r.weight, int(reason.id in r.origin and reason.id in r.ticked)) for r in rows], z)
    seldom = bool(raised) and raised.hi < floor

    stands = bool(passing) and not failing
    if not reason.asked:
        verdict = "gap" if stands else "rare" if seldom else "open"
    elif stands:
        verdict = "write"
    elif clear_panel_gap:
        verdict = "panel"
    elif not steps["all"]["pass"]:
        if seldom:
            verdict = "rare"
        else:
            verdict = "have" if est["all"] and est["all"].hi < floor and both.p > raised.p / 2 else "open"
    elif not steps["own"]["pass"]:
        # Falling short is no proof of the cause: the prompted mentions must clear the floor by themselves.
        named = share([(r.person, r.weight, int(r.origin.get(reason.id) == "prompted" and reason.id not in r.ticked))
                       for r in rows], z)
        verdict = "echo" if named and named.lo >= floor else "open"
    elif not steps["first"]["pass"]:
        verdict = "carry" if order and order["lo"] > 0 else "open"
    else:
        verdict = "open"

    need = room = None
    if verdict == "open":
        wants = []
        for e in panel_est.values():
            if e and e.lo < floor and e.p > floor:
                wants.append(e.n / e.n_eff * z * z * floor * (1 - floor) / (e.p - floor) ** 2)
            elif e and e.p <= floor:
                wants.append(None)
        need = None if not wants or None in wants else int(max(wants)) + 1
    if verdict in ("write", "gap"):
        room = min(1 - bar(floor, e.n_eff, z) / e.p for e in panel_est.values())

    counts = Counter()
    for r in rows:
        o = r.origin.get(reason.id)
        if o is None:
            continue
        if reason.id in r.ticked:
            counts["ticked"] += 1
        elif o == "prompted":
            counts["prompted"] += 1
        else:
            counts["counted" if r.order == FIRST else "after_survey"] += 1
    split = stands and any(clearly_above(p, q) for p in passing for q in passing if p != q)
    return {"id": reason.id, "split": split, "label": reason.label, "asked": reason.asked, "steps": steps,
            "panels": panels, "order": order, "verdict": verdict, "need": need, "room": room,
            "raised": _view(raised, floor),
            "counts": {k: counts[k] for k in ("counted", "after_survey", "prompted", "ticked")}}


def _words(r: dict, floor: float) -> tuple[str, str]:
    """What happened to this finding, and the sentence that may go in the manuscript."""
    name, s, v, order = r["label"], r["steps"], r["verdict"], r["order"]
    each = "; ".join(f"{p['name']} {pct(p['p'])} [{pct(p['lo'])}, {pct(p['hi'])}], n = {p['n']}"
                     for p in r["panels"] if p["p"] is not None)
    if v == "write":
        where = {1: "the one panel", 2: "both panels"}.get(len(r["panels"]), "every panel")
        apart = " The panels clearly differ, so give a figure for each and no pooled one." if r["split"] else ""
        return (f"It holds in {where} among people who had not seen "
                f"the survey yet.{apart} It would still hold if up to {int(100 * r['room'])}% of the counted "
                "mentions were coded wrongly.",
                f"Among respondents interviewed before the survey, “{name}” was raised without the interviewer naming "
                f"it, and was then left unticked, in a share of interviews above {pct(floor)} ({each}).")
    if v == "gap":
        return ("The questionnaire has no item for it, so nobody could tick it. This is a reason to add an item. "
                "It does not show that talking finds more than a list would.",
                f"“{name}”, which the questionnaire did not offer, was raised without the interviewer naming it by "
                f"respondents interviewed first ({each}).")
    if v == "have":
        return (f"Most people who raise it in the interview also tick it in the survey. Only {pct(s['all']['p'])} of "
                "interviews add it.",
                f"The interview added little on “{name}”: it was raised but not ticked in {pct(s['all']['p'])} of "
                f"interviews [{pct(s['all']['lo'])}, {pct(s['all']['hi'])}].")
    if v == "rare":
        e = r["raised"]
        return (f"Only {pct(e['p'])} of interviews raise it at all, ticked or not. That is below the floor.",
                f"“{name}” was seldom raised in the interview: in {pct(e['p'])} of interviews "
                f"[{pct(e['lo'])}, {pct(e['hi'])}].")
    if v == "echo":
        return (f"The first count was {pct(s['all']['p'])}. Without the interviews in which the interviewer named it "
                f"first, {pct(s['own']['p'])} is left, and that does not clear the floor.",
                f"In {pct(s['all']['p'] - s['own']['p'])} of interviews “{name}” came up only after the interviewer "
                "had named it, and was left unticked. We do not count these as new disclosures.")
    if v == "carry":
        return (f"Interviewed after the survey, {pct(order['survey_first'])} say it without ticking it. Interviewed "
                f"before, {pct(order['interview_first'])}. If chance decided the order, "
                "the difference comes from doing the survey first.",
                f"“{name}” shows an order effect: {pct(order['survey_first'])} after the survey against "
                f"{pct(order['interview_first'])} before it, a difference of {100 * order['d']:.1f} points "
                f"[{100 * order['lo']:.1f}, {100 * order['hi']:.1f}].")
    if v == "panel":
        good = " and ".join(p["name"] for p in r["panels"] if p["pass"])
        return (f"It holds in {good} only, and the panels clearly differ. A pooled figure would hide that.",
                f"“{name}” was raised unprompted and left unticked at a rate above {pct(floor)} in {good} only "
                f"({each}).")
    if r["need"]:
        why = (f"The share may be above the floor, but the interval is too wide to say. At this rate it would take "
               f"about {r['need']:,} interviews before the survey in each panel.")
    else:
        why = ("The share in people who had not seen the survey yet is not clearly above the floor. These "
               "data cannot settle it.")
    return why, f"“{name}” is not settled by these data ({each})." if each else f"“{name}” cannot be estimated here."


def build(rows: list[Row], book: list[Reason], settings: Settings) -> dict:
    if settings.topic:
        rows = [r for r in rows if r.topic == settings.topic]
    z = z_for(len(book) if settings.correct else 1)
    reasons = [_judge(reason, rows, settings.floor, z) for reason in book]
    changed = settings != PLANNED
    for r in reasons:
        r["why"], r["sentence"] = _words(r, settings.floor)
        if changed:
            r["sentence"] += " Exploratory: the settings were changed after the results were seen."
    asked = [r for r in reasons if r["asked"]]
    left = {k: sum(r["steps"][k]["pass"] for r in asked) for k in ("all", "own", "first")}
    left["panels"] = sum(r["verdict"] == "write" for r in asked)
    return {"interviews": len(rows), "people": len({r.person for r in rows}), "asked": len(asked), "left": left,
            "panels": sorted({r.panel for r in rows}), "z": z, "tests": len(book) if settings.correct else 1,
            "floor": settings.floor, "changed": changed, "reasons": reasons}


FOLLOW_CAP = 3  # three or more follow-ups are one class


def for_whom(rows: list[Row], book: list[Reason], column: str) -> dict:
    """Do groups differ in how often the interview adds something, and is it the number of follow-ups they got?"""
    asked = {r.id for r in book if r.asked}
    data = defaultdict(list)
    for r in rows:
        if r.order == FIRST and r.groups.get(column):
            new = any(o == "own" and k in asked and k not in r.ticked for k, o in r.origin.items())
            data[r.groups[column]].append((r, int(new)))
    names = sorted(data, key=lambda g: (-len({r.person for r, _ in data[g]}), g))
    if not names:
        return {"column": column, "groups": [], "reference": None}
    ref = names[0]
    plain, z = z_for(1), z_for(len(names) - 1)
    mix = defaultdict(float)
    for r, _ in (x for g in names for x in data[g]):
        mix[min(r.follow_ups, FOLLOW_CAP)] += r.weight

    def line(g):
        e = share([(r.person, r.weight, y) for r, y in data[g]], plain)
        w = sum(r.weight for r, _ in data[g]) or 1
        return {"name": g, "n": len(data[g]), "people": len({r.person for r, _ in data[g]}),
                "p": e.p if e else None, "lo": e.lo if e else None, "hi": e.hi if e else None,
                "follow_ups": sum(r.weight * r.follow_ups for r, _ in data[g]) / w,
                "words": sum(r.weight * r.words for r, _ in data[g]) / w,
                "gap": None, "same": None, "reading": "reference" if g == ref else "none"}

    def parts(g, classes):
        """Raw and standardised share, with what each person adds to their error."""
        w = sum(r.weight for r, _ in data[g])
        raw = sum(r.weight * y for r, y in data[g]) / w
        total = sum(mix[c] for c in classes)
        std, each_raw, each_std = 0.0, defaultdict(float), defaultdict(float)
        for r, y in data[g]:
            each_raw[r.person] += r.weight * (y - raw) / w
        for c in classes:
            cell = [(r, y) for r, y in data[g] if min(r.follow_ups, FOLLOW_CAP) == c]
            cw = sum(r.weight for r, _ in cell)
            cp = sum(r.weight * y for r, y in cell) / cw
            std += mix[c] / total * cp
            for r, y in cell:
                each_std[r.person] += mix[c] / total * r.weight * (y - cp) / cw
        return raw, std, each_raw, each_std

    def limits(d, *people):
        var = sum(len(p) / (len(p) - 1) * sum(v * v for v in p.values()) for p in people)
        return {"d": d, "lo": d - z * var ** 0.5, "hi": d + z * var ** 0.5}

    out = [line(g) for g in names]
    for x in out[1:]:
        g = x["name"]
        classes = {min(r.follow_ups, FOLLOW_CAP) for r, _ in data[g]} & {min(r.follow_ups, FOLLOW_CAP)
                                                                         for r, _ in data[ref]}
        if x["people"] < 2 or out[0]["people"] < 2 or not classes:
            x["reading"] = "thin"
            continue
        raw1, std1, a1, b1 = parts(g, classes)
        raw0, std0, a0, b0 = parts(ref, classes)
        x["gap"] = limits(raw1 - raw0, a1, a0)
        x["same"] = limits(std1 - std0, b1, b0)
        move = [{who: a[who] - b[who] for who in a} for a, b in ((a1, b1), (a0, b0))]
        shift = limits((raw1 - raw0) - (std1 - std0), *move)

        def clear(e):
            return e["lo"] > 0 or e["hi"] < 0
        x["covered"] = sum(mix[c] for c in classes) / sum(mix.values())
        if not clear(x["gap"]):
            x["reading"] = "none"
        elif clear(shift) and abs(x["same"]["d"]) < abs(x["gap"]["d"]):
            x["reading"] = "part" if clear(x["same"]) else "follow"
        else:
            x["reading"] = "stands"
    return {"column": column, "reference": ref, "groups": out}
