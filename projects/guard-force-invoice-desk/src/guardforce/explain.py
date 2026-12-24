"""Turns one result into the words, facts and time lanes a manager can put in front of the vendor."""
from datetime import timedelta

from .tables import EPOCH, stamp

TITLES = {
    "unproven": "No proof yet that the officer was there",
    "open_unbilled": "Post stood open and nobody billed it",
    "unqualified": "Officer without a valid credential",
    "double_billed": "One officer billed in two places",
    "not_worked": "Billed, but not on post",
    "over_headcount": "More officers than ordered",
    "not_ordered": "Hours nobody ordered",
    "outside_period": "Shift outside the invoice week",
    "overtime": "Overtime nobody approved",
    "holiday_rate": "Holiday rate on a normal day",
    "rate": "Rate above the contract",
    "hours": "More hours than the shift has",
    "arithmetic": "Line does not add up",
}
WHY_HELD = {"outage": "the clock reader was down", "no_clock_out": "there is a clock-in but no clock-out",
            "two_posts": "the officer is recorded on two posts at once"}


def usd(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def hours(m: int) -> str:
    h, r = divmod(m, 60)
    return f"{h} h {r} min" if h and r else f"{h} h" if h else f"{r} min"


def when(m: int) -> str:
    return (EPOCH + timedelta(minutes=m)).strftime("%a %H:%M")


def rate(v) -> str:
    return f"{usd(round(float(v)))}/h"


def join(windows: list[tuple[int, int]]) -> list[list[int]]:
    out: list[list[int]] = []
    for a, b in windows:
        if out and out[-1][1] == a:
            out[-1][1] = b
        else:
            out.append([a, b])
    return out


def spans(windows) -> str:
    return ", ".join(f"{when(a)} to {when(b)}" for a, b in windows)


def seen(f, officer: str, a: int, b: int) -> list[dict]:
    out = []
    for o, p, x, y, still_open, source in f.records:
        if o == officer and x < b + 120 and y > a - 120:
            name = f.case.posts[p].name if p in f.case.posts else p
            text = f"{when(x)}, no clock-out" if still_open else f"{when(x)} to {when(y)}"
            out.append({"from": x, "to": min(y, b) if still_open else y, "post": p, "open": still_open,
                        "text": f"{text} on {name}" + (f" ({source})" if source else "")})
    return sorted(out, key=lambda r: r["from"])


def explain(f, ln, reason: str, cents: int, parts: list[dict], gap: dict | None = None) -> dict:
    terms = f.case.terms
    if gap:
        return explain_gap(f, cents, gap)
    post = f.case.posts.get(ln.post)
    name = post.name if post else ln.post
    state = "hold" if reason == "unproven" else reason
    hit = [p for p in parts if p["state"] == state] or [p for p in parts if p["state"] == "ok"] or parts
    windows = join([(p["from"], p["to"]) for p in hit])
    minutes = sum(p["to"] - p["from"] for p in hit)
    whys = {p["why"] for p in hit}
    first = next(iter(hit))
    records = seen(f, ln.officer, ln.start, ln.end)
    contract_rate = post.rate if post else ln.rate
    text, rule = {
        "unproven": lambda: (
            f"Officer {ln.officer} was billed for {hours(minutes)} that no record proves, because "
            f"{' and '.join(WHY_HELD[w] for w in sorted(whys) if w in WHY_HELD)}. That is not proof of absence. Ask for "
            "the sign-in sheet or the tour log before you dispute it.",
            "Pay on proof. A missing record is held while there is a reason for it."),
        "unqualified": lambda: (
            f"Officer {ln.officer} stood the post for {hours(minutes)} without a valid {first['why'].replace('_', ' ')}. "
            "The post counts as uncovered for that time."
            + (" No valid one is on file for the end of this week either: take the officer off the post until there is one."
               if f.lacking(ln.officer, ln.post, f.cuts.index(f.period[1]) - 1)
               else ""),
            f"This post requires: {', '.join(post.requires).replace('_', ' ') if post else ''}. "
            "Hours without it are not billable."),
        "double_billed": lambda: (
            f"Officer {ln.officer} is also billed on line {first['why']} for the same {hours(minutes)}. Only one can be "
            "right. The line with the better clock record is kept.",
            "One officer, one post at a time."),
        "not_worked": lambda: (
            f"The line bills {hours(minutes)} that the clock records do not support"
            + (": they show the officer on another post." if "elsewhere" in whys else
               ", and the vendor gave no proof." if "no_proof" in whys else "."),
            f"Gaps up to {terms['grace']} min are forgiven. Longer gaps count in full."),
        "over_headcount": lambda: (
            f"The post orders and approvals call for {first['why']} officer{'' if first['why'] == '1' else 's'} here. "
            "Those places are taken by lines with better records or an earlier place on the invoice.",
            "Extra officers need a written approval from the client."),
        "not_ordered": lambda: (
            f"No post order or approval asks for cover on {name} in this time.",
            "Extra hours need a written approval from the client."),
        "outside_period": lambda: (
            "This time is not in the week this invoice covers. It may be paid already.", "One invoice, one week."),
        "overtime": lambda: (
            f"Billed as overtime at {rate(ln.rate)}. No approval covers this shift, so it is payable at the contract rate "
            f"of {rate(contract_rate)}. The hours themselves are paid.",
            "Overtime is billable only when the client asked for it."),
        "holiday_rate": lambda: (
            f"Billed at {rate(ln.rate)} as holiday time. The day is not on the contract's holiday list, so "
            f"{rate(contract_rate)} applies.", "Holiday rate on listed holidays only."),
        "rate": lambda: (
            f"Billed at {rate(ln.rate)}. The contract allows {rate(first['rate'])} here.", "Contract rate for this post."),
        "hours": lambda: (
            f"The line bills {hours(ln.minutes)}, but {when(ln.start)} to {when(ln.end)} is {hours(ln.end - ln.start)}.",
            "Billed hours cannot exceed the shift."),
        "arithmetic": lambda: (
            f"{hours(ln.minutes)} at {rate(ln.rate)} is {usd(round(ln.minutes * ln.rate / 60))}. "
            f"The line says {usd(ln.amount)}.", "Hours times rate."),
    }[reason]()
    facts = [["Ordered", ordered_text(f, ln.post, ln.start, ln.end)],
             ["Billed", f"Line {ln.id}: {when(ln.start)} to {when(ln.end)}, {hours(ln.minutes)} {ln.type} at "
                        f"{rate(ln.rate)}, {usd(ln.amount)}"],
             ["Clock record", "; ".join(r["text"] for r in records) or "None for this officer near this shift"]]
    cards = [f"{c.replace('_', ' ')} valid {stamp(a)[:10]} to {stamp(b - 1)[:10]}" + (f" ({ref})" if ref else "")
             for o, c, a, b, ref in f.case.credentials if o == ln.officer]
    if reason == "unqualified":
        facts.append(["Credentials on file", "; ".join(cards) or "None"])
    proofs = [r["reference"] for r in f.case.rulings if r["kind"] == "proof" and r["line"] == ln.id]
    if proofs:
        facts.append(["Proof accepted", "; ".join(proofs)])
    facts.append(["Contract", rule])
    return {
        "id": f"{ln.id}:{reason}", "kind": "hold" if reason == "unproven" else "dispute", "reason": reason,
        "title": TITLES[reason], "line": ln.id, "officer": ln.officer, "post": ln.post, "post_name": name,
        "critical": bool(post and post.critical), "cents": cents, "minutes": minutes, "when": spans(windows),
        "text": text, "facts": facts, "missing": first["why"].split(", ") if reason == "unqualified" else [],
        "windows": [[stamp(a), stamp(b)] for a, b in windows],
        "lanes": lanes(f, ln.post, ln.start, ln.end, [[ln.start, ln.end, "billed"]], records,
                       result_lane(parts)),
    }


def result_lane(parts: list[dict]) -> list[list]:
    out: list[list] = []
    for p in parts:
        if out and out[-1][2] == p["state"]:
            out[-1][1] = p["to"]
        else:
            out.append([p["from"], p["to"], p["state"]])
    return out


def explain_gap(f, cents: int, g: dict) -> dict:
    p, a, b = g["post"], g["from"], g["to"]
    near = sorted((ln for ln in f.case.lines if ln.post == p.code and ln.start <= b and ln.end >= a),
                  key=lambda ln: ln.start)
    billed = [[ln.start, ln.end, "billed"] for ln in near]
    lo, hi = min([a - 60, *(x[0] for x in billed)]), max([b + 60, *(x[1] for x in billed)])
    records = sorted(({"from": x, "to": y, "post": q, "open": o} for _, q, x, y, o, _ in f.records
                      if q == p.code and x < hi and y > lo), key=lambda r: r["from"])
    text = (f"{p.name} had no officer for {hours(g['minutes'])}. The vendor did not bill it, so the invoice looks clean. "
            "Only the post orders show the gap.")
    credit = (f"Critical post: {usd(f.case.terms['credit_hour'])} credit for each hour without a qualified officer."
              if p.critical else "Not a critical post, so no credit. It still lowers the fill rate.")
    return {
        "id": f"gap:{p.code}:{stamp(a)}", "kind": "gap", "reason": "open_unbilled", "title": TITLES["open_unbilled"],
        "line": None, "officer": None, "post": p.code, "post_name": p.name, "critical": p.critical, "cents": cents,
        "minutes": g["minutes"], "when": spans([(a, b)]), "text": text, "missing": [],
        "facts": [["Ordered", ordered_text(f, p.code, a, b)],
                  ["Billed", "; ".join(f"Line {ln.id}: {when(ln.start)} to {when(ln.end)}" for ln in near)
                   or "Nothing near this time"],
                  ["Clock record", "No officer on this post in the gap"], ["Contract", credit]],
        "windows": [[stamp(a), stamp(b)]],
        "lanes": lanes(f, p.code, lo, hi, billed, records, [[a, b, "open"]]),
    }


def ordered_text(f, post: str, a: int, b: int) -> str:
    counts = sorted({f.need.get((post, i), 0) for i in f.pieces(a, b)})
    if counts in ([], [0]):
        return "Nothing"
    p = f.case.posts.get(post)
    n = str(counts[0]) if len(counts) == 1 else f"{counts[0]} to {counts[-1]}"
    return f"{n} officer{'' if n == '1' else 's'} on {p.name if p else post}, contract rate {rate(p.rate) if p else ''}"


def lanes(f, post: str, a: int, b: int, billed: list, records: list[dict], result: list) -> dict:
    ordered = join([(max(f.cuts[i], a), min(f.cuts[i + 1], b)) for i in f.pieces(a, b) if f.need.get((post, i))])
    clip = [[max(r["from"], a), min(r["to"], b),
             "unproven" if r["open"] else "record" if r["post"] == post else "elsewhere"] for r in records]
    return {"from": a, "to": b, "ordered": [[x, y, "ordered"] for x, y in ordered], "billed": billed,
            "record": [c for c in clip if c[0] < c[1]], "result": result}
