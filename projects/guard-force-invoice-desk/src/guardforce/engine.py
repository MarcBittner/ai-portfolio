"""Matches post orders, clock records, credentials and invoice lines minute by minute.

All times are cut at every start and end in the case, so each piece between two cuts has one answer.
"""
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import timedelta
from fractions import Fraction

from .explain import explain, hours, spans, usd
from .tables import DAY, Case, CaseError, Line, stamp

WORK_LIMIT = 100_000
OPEN_RECORD = 16 * 60
# Which minutes an unbilled break is set against, first to last.
BREAK_ORDER = ["not_worked", "hold", "ok"]


def half_up(x: Fraction) -> int:
    return int(x + Fraction(1, 2))


def runs(pieces):
    """Joins neighbours with the same key: (start, end, key, weight) -> [start, end, key, weighted minutes]."""
    out: list[list] = []
    for a, b, key, weight in pieces:
        if out and out[-1][2] == key and out[-1][1] == a:
            out[-1][1] = b
            out[-1][3] += (b - a) * weight
        else:
            out.append([a, b, key, (b - a) * weight])
    return out


class Facts:
    """Who was where, who was allowed, and how many were ordered, for every piece of time."""

    def __init__(self, case: Case):
        self.case = case
        start = case.terms["period_start"]
        self.period = (start, start + case.terms["period_days"] * DAY)
        self.line = {ln.id: ln for ln in case.lines}
        times = [(ln.start, ln.end) for ln in case.lines] + [self.period]
        times += [w[:2] for p in case.posts.values() for w in p.windows] + [(a, b) for _, _, a, b, _, _ in case.approvals]
        times += [(a, b) for _, a, b, _ in case.outages] + [(a, b) for _, _, a, b, _ in case.credentials]
        times += [(r["from"], r["to"]) for r in case.rulings if r["kind"] == "proof"]
        self.clock_ins = defaultdict(list)
        for o, _, a, _, _ in sorted(case.records, key=lambda r: r[2]):
            self.clock_ins[o].append(a)
        self.cards, self.down, self.overtime = defaultdict(list), defaultdict(list), defaultdict(list)
        for o, c, a, b, _ in case.credentials:
            self.cards[o].append((c, a, b))
        for site, a, b, _ in case.outages:
            self.down[site].append((a, b))
        for _, p, a, b, _, ot in case.approvals:
            if ot:
                self.overtime[p].append((a, b))
        self.places: dict = {}
        self.records = [(o, p, a, b if b is not None else self.open_until(o, a), b is None, s)
                        for o, p, a, b, s in case.records]
        times += [(r[2], r[3]) for r in self.records] + [(h, h + DAY) for h in case.terms["holidays"]]
        self.cuts = sorted({t for s in times for t in s})
        painted = [(ln.start, ln.end) for ln in case.lines] + [(r[2], r[3]) for r in self.records]
        painted += [w[:2] for p in case.posts.values() for w in p.windows] + [(a, b) for _, _, a, b, _, _ in case.approvals]
        if sum(len(self.pieces(a, b)) for a, b in painted) > WORK_LIMIT:
            raise CaseError([{"table": "invoice", "row": 1, "message": "too many overlapping times for this page; "
                              "send one week or one site at a time"}])
        self.closed, self.open, self.need = defaultdict(set), defaultdict(set), defaultdict(int)
        self.active, self.by_officer = defaultdict(list), defaultdict(list)
        self.verified, self.denied = {}, set()
        for o, p, a, b, is_open, _ in self.records:
            for i in self.pieces(a, b):
                (self.open if is_open else self.closed)[o, i].add(p)
        for p in case.posts.values():
            for a, b, n in p.windows:
                for i in self.pieces(a, b):
                    self.need[p.code, i] += n
        for _, p, a, b, extra, _ in case.approvals:
            for i in self.pieces(max(a, self.period[0]), min(b, self.period[1])):
                self.need[p, i] += extra
        for ln in case.lines:
            for i in self.pieces(ln.start, ln.end):
                self.active[ln.post, i].append(ln)
                self.by_officer[ln.officer, i].append(ln)
        for r in case.rulings:
            ln = self.line[r["line"]]
            if r["kind"] == "proof":
                for i in self.pieces(max(r["from"], ln.start), min(r["to"], ln.end)):
                    self.verified[ln.officer, i] = ln.post
            elif r["kind"] == "no_proof":
                self.denied.update((ln.officer, ln.post, i) for i in self.pieces(ln.start, ln.end))

    def open_until(self, officer: str, start: int) -> int:
        ins = self.clock_ins[officer]
        return min([start + OPEN_RECORD, *ins[bisect_right(ins, start):][:1]])

    def pieces(self, a: int, b: int) -> range:
        return range(bisect_left(self.cuts, a), bisect_left(self.cuts, b)) if a < b else range(0)

    def presence(self, officer: str, post: str, i: int) -> tuple[str, str]:
        if (officer, i) in self.verified:
            return ("yes", "proof") if self.verified[officer, i] == post else ("no", "elsewhere")
        closed, still_open = self.closed.get((officer, i), ()), self.open.get((officer, i), ())
        if closed and post not in closed:
            return "no", "elsewhere"
        if len(closed) == 1:
            return "yes", "record"
        if closed:
            why = "two_posts"
        elif post in still_open:
            why = "no_clock_out"
        elif still_open:
            return "no", "elsewhere"
        elif self.outage(post, i):
            why = "outage"
        else:
            return "no", "no_record"
        return ("no", "no_proof") if (officer, post, i) in self.denied else ("unknown", why)

    def outage(self, post: str, i: int) -> bool:
        p = self.case.posts.get(post)
        return bool(p) and any(a <= self.cuts[i] < b for a, b in self.down.get(p.site, ()))

    def lacking(self, officer: str, post: str, i: int) -> list[str]:
        p = self.case.posts.get(post)
        held = {c for c, a, b in self.cards.get(officer, ()) if a <= self.cuts[i] < b}
        return [c for c in (p.requires if p else []) if c not in held]

    def officers_ahead(self, ln: Line, i: int) -> int:
        """How many other qualified officers have a better claim on this post: proven first, then invoice order."""
        if (ln.post, i) not in self.places:
            good = []
            for c in self.active[ln.post, i]:
                here = self.presence(c.officer, c.post, i)[0]
                if here != "no" and not self.lacking(c.officer, c.post, i):
                    good.append((here != "yes", c.order, c.officer))
            place, seen = {}, set()
            for _, order, officer in sorted(good):
                place[order] = len(seen - {officer}) if officer in seen else len(seen)
                seen.add(officer)
            self.places[ln.post, i] = place
        return self.places[ln.post, i][ln.order]


def judge(f: Facts, ln: Line, i: int) -> tuple[str, str]:
    """The first rule that stops a minute decides it, so no minute can be disputed twice."""
    if not f.period[0] <= f.cuts[i] < f.period[1]:
        return "outside_period", ""
    if len(claims := f.by_officer[ln.officer, i]) > 1:
        rank = {"yes": 0, "unknown": 1, "no": 2}
        best = min(claims, key=lambda c: (rank[f.presence(c.officer, c.post, i)[0]], c.order))
        if best is not ln:
            return "double_billed", best.id
    wanted = f.need.get((ln.post, i), 0)
    if not wanted:
        return "not_ordered", ""
    here, why = f.presence(ln.officer, ln.post, i)
    if here == "no":
        return "not_worked", why
    if missing := f.lacking(ln.officer, ln.post, i):
        return "unqualified", ", ".join(missing)
    if f.officers_ahead(ln, i) >= wanted:
        return "over_headcount", str(wanted)
    return ("ok", why) if here == "yes" else ("hold", why)


def allowed_rate(f: Facts, ln: Line, t: int) -> Fraction:
    terms, base = f.case.terms, Fraction(f.case.posts[ln.post].rate) if ln.post in f.case.posts else Fraction(ln.rate)
    if ln.type == "OT" and any(a <= t < b for a, b in f.overtime.get(ln.post, ())):
        return base * Fraction(terms["overtime"])
    if ln.type == "HOL" and t - t % DAY in terms["holidays"]:
        return base * Fraction(terms["holiday"])
    return base


def split_line(f: Facts, ln: Line) -> dict:
    """Splits one billed amount into payable, disputed (by reason) and held cents."""
    grace = f.case.terms["grace"]
    pieces = []
    for i in f.pieces(ln.start, ln.end):
        state, why = judge(f, ln, i)
        pieces.append((f.cuts[i], f.cuts[i + 1], (state, why, allowed_rate(f, ln, f.cuts[i])), 1))
    # Grace is measured on the whole gap, whatever the pieces inside it are.
    state_runs = runs([(a, b, k[0], 1) for a, b, k, _ in pieces])
    forgiven = [(a, b) for a, b, k, _ in state_runs if k in ("not_worked", "hold") and b - a <= grace]
    parts = []
    for a, b, (state, why, rate), _ in pieces:
        if any(x <= a < y for x, y in forgiven):
            state, why = "ok", "grace"
        parts.append({"from": a, "to": b, "state": state, "why": why, "rate": rate, "minutes": b - a})
    span = ln.end - ln.start
    unbilled = max(0, span - ln.minutes)
    order = {s: n for n, s in enumerate(BREAK_ORDER)}
    for p in sorted(parts, key=lambda p: (order.get(p["state"], 9), p["from"])):
        cut = min(unbilled, p["minutes"])
        p["minutes"] -= cut
        unbilled -= cut
    sums: dict[str, Fraction] = defaultdict(Fraction)
    dearer = {"OT": "overtime", "HOL": "holiday_rate"}.get(ln.type, "rate")
    for p in parts:
        billed = Fraction(ln.rate * p["minutes"], 60)
        if p["state"] not in ("ok", "hold"):
            sums[p["state"]] += billed
            continue
        right = min(billed, p["rate"] * p["minutes"] / 60)
        if billed > right:
            base = f.case.posts[ln.post].rate if ln.post in f.case.posts else ln.rate
            sums[dearer if p["rate"] == base else "rate"] += billed - right
        if p["state"] == "hold":
            sums["unproven"] += right
    if ln.minutes > span:
        sums["hours"] += Fraction(ln.rate * (ln.minutes - span), 60)
    wrong_sum = ln.amount - half_up(Fraction(ln.rate * ln.minutes, 60))
    if wrong_sum > 0:
        sums["arithmetic"] += wrong_sum
    cut = {k: c for k, v in sums.items() if (c := half_up(v)) > 0}
    # A line can add up to less than its own hours x rate; the cuts then shrink to what was billed.
    over = sum(cut.values()) - ln.amount
    for k in sorted(cut, key=lambda k: k != "unproven"):
        take = min(max(over, 0), cut[k])
        cut[k] -= take
        over -= take
    return {"parts": parts, "cut": {k: v for k, v in cut.items() if v}}


def cover(f: Facts) -> dict:
    """What each post had, minute by minute, whether or not anybody billed for it."""
    grace, posts, gaps, credits = f.case.terms["grace"], [], [], []
    present = defaultdict(set)
    for (o, i), where in f.closed.items():
        for p in where:
            present[p, i].add(o)
    for (o, i), where in f.open.items():
        for p in where:
            present[p, i].add(o)
    for (o, i), p in f.verified.items():
        present[p, i].add(o)
    ordered = defaultdict(list)
    for (code, i), n in sorted(f.need.items(), key=lambda x: x[0][1]):
        if n:
            ordered[code].append(i)
    for p in f.case.posts.values():
        raw = []
        for i in ordered[p.code]:
            n = f.need[p.code, i]
            count = {"covered": 0, "unproven": 0, "unqualified": 0}
            for o in present[p.code, i] | {ln.officer for ln in f.active.get((p.code, i), [])}:
                here = f.presence(o, p.code, i)[0]
                if here != "no":
                    lacking = f.lacking(o, p.code, i)
                    count["unqualified" if lacking else "covered" if here == "yes" else "unproven"] += 1
            left, slots = n, {}
            for k, v in count.items():
                slots[k] = min(v, left)
                left -= slots[k]
            slots["open"] = left
            raw.append((f.cuts[i], f.cuts[i + 1], slots, n > len(f.active.get((p.code, i), []))))
        for k in ("open", "unproven"):
            short = runs([(a, b, bool(s[k]), 1) for a, b, s, _ in raw])
            forgiven = {i for a, b, hit, _ in short if hit and b - a <= grace for i in f.pieces(a, b)}
            for i, (_, _, s, _) in zip(ordered[p.code], raw, strict=True):
                if i in forgiven:
                    s["covered"] += s[k]
                    s[k] = 0
        total = {k: sum((b - a) * s[k] for a, b, s, _ in raw) for k in ("covered", "unproven", "unqualified", "open")}
        worst = runs([(a, b, next(k for k in ("open", "unqualified", "unproven", "covered") if s[k]), 1)
                      for a, b, s, _ in raw])
        bare = [(a, b, "bare", s["open"] + s["unqualified"]) for a, b, s, _ in raw if s["open"] + s["unqualified"]]
        if p.critical:
            for a, b, _, m in runs(bare):
                credits.append({"post": p.code, "from": a, "to": b, "when": spans([(a, b)]), "minutes": m,
                                "cents": half_up(Fraction(m * f.case.terms["credit_hour"], 60))})
        for a, b, _, m in runs([(a, b, "gap", s["open"]) for a, b, s, unbilled in raw if s["open"] and unbilled]):
            gaps.append({"post": p, "from": a, "to": b, "minutes": m})
        posts.append({"code": p.code, "name": p.name, "site": p.site, "critical": p.critical, **total,
                      "ordered": sum(total.values()), "segments": [[a, b, k] for a, b, k, _ in worst]})
    return {"posts": posts, "gaps": gaps, "credits": credits}


def vendor_step(terms: dict, c: dict) -> dict:
    fill, target = c["fill"], float(terms["fill_target"])
    out = {"code": "none", "title": "No formal step", "reasons": [
        f"Fill rate {fill:.2f}% meets the {target:g}% target and nobody stood a post without the right card."]}
    why = []
    if c["ordered"] and fill < target:
        why.append(f"Fill rate {fill:.2f}% is under the {target:g}% target.")
    if c["unqualified"]:
        why.append(f"Officers without a valid credential stood posts for {hours(c['unqualified'])}.")
    if why:
        out = {"code": "warning", "title": "Written warning", "reasons": why}
    if c["critical_uncovered"] > terms["cure_minutes"]:
        out = {"code": "cure", "title": "Cure notice", "reasons": [
            f"Critical posts went {hours(c['critical_uncovered'])} without a qualified officer. "
            f"The contract allows {hours(terms['cure_minutes'])} a week.", *why]}
    return out


def settle(case: Case) -> dict:
    f = Facts(case)
    findings, lines = [], []
    waived = {(r["line"], r["reason"]) for r in case.rulings if r["kind"] == "pay_anyway"}
    for ln in case.lines:
        s = split_line(f, ln)
        held = s["cut"].get("unproven", 0)
        disputed = 0
        for reason, amount in s["cut"].items():
            if (ln.id, reason) in waived and reason != "unproven":
                continue
            disputed += amount if reason != "unproven" else 0
            findings.append(explain(f, ln, reason, amount, s["parts"]))
        lines.append({"line": ln.id, "billed": ln.amount, "disputed": disputed, "held": held,
                      "payable": ln.amount - disputed - held})
    c = cover(f)
    for g in c["gaps"]:
        credit = half_up(Fraction(g["minutes"] * case.terms["credit_hour"], 60)) if g["post"].critical else 0
        findings.append(explain(f, None, "open_unbilled", credit, [], g))
    total = {k: sum(p[k] for p in c["posts"]) for k in ("ordered", "covered", "unqualified", "unproven", "open")}
    total["critical_uncovered"] = sum(x["minutes"] for x in c["credits"])
    lost = total["open"] + total["unqualified"]
    total["fill"] = round(100 * (total["ordered"] - lost) / total["ordered"], 2) if total["ordered"] else 100.0
    m = {k: sum(x[k] for x in lines) for k in ("billed", "payable", "disputed", "held")}
    full = sum(x["cents"] for x in c["credits"])
    m["credit"] = min(full, half_up(m["billed"] * Fraction(case.terms["credit_cap"]) / 100), m["payable"])
    m["credit_capped"] = m["credit"] < full
    m["pay_now"] = m["payable"] - m["credit"]
    order = {"hold": 0, "gap": 1, "dispute": 2}
    findings.sort(key=lambda x: (order[x["kind"]], x["kind"] != "dispute" and not x["critical"], -x["cents"], x["id"]))
    return {"money": m, "cover": total, "step": vendor_step(case.terms, total), "findings": findings, "lines": lines,
            "posts": c["posts"], "credits": c["credits"]}


def review(case: Case) -> dict:
    out = settle(case)
    held = {x["line"] for x in out["findings"] if x["kind"] == "hold"}
    worst = out
    if held:
        denied = [{"kind": "no_proof", "line": x, "reference": ""} for x in sorted(held)]
        worst = settle(Case(**{**case.__dict__, "rulings": case.rulings + denied}))
    out["worst"] = {"disputed": worst["money"]["disputed"], "pay_now": worst["money"]["pay_now"],
                    "credit": worst["money"]["credit"], "fill": worst["cover"]["fill"], "step": worst["step"]}
    terms = case.terms
    notes = []
    if terms["invoice_total"] is not None and terms["invoice_total"] != out["money"]["billed"]:
        notes.append(f"The lines add up to {usd(out['money']['billed'])}, but the invoice total says "
                     f"{usd(terms['invoice_total'])}. Ask for a corrected invoice.")
    unknown = sorted({r[1] for r in case.records} - set(case.posts))
    if unknown:
        notes.append(f"Clock records name posts that are not in the post orders: {', '.join(unknown[:5])}.")
    sites = {p.site for p in case.posts.values()}
    if strange := sorted({site for site, *_ in case.outages} - sites):
        notes.append(f"Reader outages name sites that are not in the post orders, so they excuse no line: "
                     f"{', '.join(strange[:5])}.")
    a, b = terms["period_start"], terms["period_start"] + terms["period_days"] * DAY
    out.update(notes=notes, invoice=terms["invoice_number"], period=[a, b], period_text=[stamp(a), stamp(b)],
               budget=terms["budget"],
               decide_by=(terms["received"] + timedelta(days=terms["decide_days"])).isoformat())
    return out
