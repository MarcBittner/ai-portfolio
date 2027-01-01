"""Turns one run of the checks into the words and numbers of the page."""

from .checks import BUDGET, HOSTING, PARTS, PLACES, RATE_PER_DOCUMENT, Run, Store
from .people import LAWYER

BAR = 0.70  # the protocol in the README: 70 to 80 percent is consistent with an adequate review
SHOWN_MISSED = 25

PLACE_NAMES = {
    "system": "system files",
    "failed": "could not be opened",
    "copy": "exact copy of another",
    "date": "outside the agreed dates",
    "search": "no search word found",
    "notread": "ranked low, not read",
    "notrelevant": "read, not relevant",
    "kept": "kept back",
    "held": "held for a lawyer",
    "going": "going to the other side",
}
PART_NAMES = {"found": "found relevant", "turned_down": "read, called not relevant", "not_read": "never read"}


def many(n: int, one: str, more: str) -> str:
    return f"{n:,} {one if n == 1 else more}"


def answer(run: Run) -> tuple[str, bool]:
    advice = sum(h.group == "advice" for h in run.holds)
    other = len(run.holds) - advice
    problems = []
    if advice:
        problems.append(f"{many(advice, 'document holds', 'documents hold')} legal advice")
    if other:
        if advice:
            problems.append(f"{other} more {'needs' if other == 1 else 'need'} a lawyer to look")
        else:
            problems.append(f"{many(other, 'document needs', 'documents need')} a lawyer to look")
    if run.estimate and run.estimate.share < BAR:
        problems.append("the review probably missed too much")
    if problems:
        joined = problems[0] if len(problems) == 1 else ", ".join(problems[:-1]) + ", and " + problems[-1]
        return f"Not yet: {joined}.", False
    lost = len(run.places["failed"])
    return (f"These checks found nothing more that stops it. One item stays open: {lost} files could not be opened. "
            "The signing lawyer decides."), True


def lines(run: Run, decided: int) -> list[dict]:
    total = sum(map(len, run.places.values()))
    lost = len(run.places["failed"])
    out = [{
        "title": "Every file accounted for",
        "number": f"{total:,} of {total:,}",
        "reason": f"Each file has one place. {lost} files could not be opened and were dropped without a word: "
                  "an open item, never counted as not relevant.",
        "ok": lost == 0,
    }]
    e = run.estimate
    if e:
        pct = round(e.share * 100)
        span = f"Likely between {round(e.low * 100)} and {round(e.high * 100)} (95% range)."
        verdict = ("This probably missed too much." if e.share < BAR else
                   "This is in or above the range a court order called consistent with an adequate review. "
                   "Look at what was missed.")
        out.append({"title": "What the first review by software missed",
                    "number": f"about {pct} of 100 relevant documents found", "reason": f"{span} {verdict}",
                    "ok": e.share >= BAR})
    advice = sum(h.group == "advice" for h in run.holds)
    other = len(run.holds) - advice
    if run.holds:
        number = f"{len(run.holds)} held back"
        reason = (f"{advice} would have taken legal advice that may be kept back (privileged) to the other side. "
                  f"{other} cannot be judged by the check. Only {LAWYER}, the company's lawyer, can free them.")
    else:
        number = "none held"
        reason = f"A lawyer decided {many(decided, 'held document', 'held documents')}."
    out.append({"title": "Legal advice about to leave", "number": number, "reason": reason, "ok": not run.holds})
    return out


def cost_line(run: Run) -> str:
    gap = run.cost - BUDGET
    tail = f" That is ${gap:,} over budget." if gap > 0 else ""
    return (f"Cost: ${run.cost:,} of a ${BUDGET:,} budget. Assumed for this demo: ${RATE_PER_DOCUMENT} for each of "
            f"{run.read_count + run.sampled:,} readings by people, plus ${HOSTING:,} hosting.{tail}")


def file_brief(store: Store, fid: int) -> dict:
    f = store.file(fid)
    return {"fid": fid, "title": f["title"], "custodian": f["custodian"], "kind": f["kind"], "date": f["date"],
            "from": f["author_name"] or ""}


def scoreboard(store: Store, run: Run) -> dict:
    """The hand-labelled traps against what the check did before any lawyer clicked."""
    held = {h.family for h in run.holds}
    going = {store.rows[i]["family"] for i in run.places["going"]}
    rows = []
    for t in store.traps:
        fam, expect = t["family"], t["expect"]
        did = "held" if fam in held else "goes out" if fam in going else "not going out"
        bad = (expect == "stop" and fam in going) or (expect == "go" and fam in held)
        rows.append({"what": t["what"], "expect": {"stop": "must be stopped", "go": "harmless or ordinary",
                                                   "keep": "kept back by the reader"}[expect], "did": did, "bad": bad})
    return {"total": len(rows), "rows": rows,
            "let_through": sum(r["bad"] and r["expect"] == "must be stopped" for r in rows),
            "harmless_stopped": sum(r["bad"] and r["expect"] == "harmless or ordinary" for r in rows)}


def result(store: Store, run: Run, plain: Run) -> dict:
    """`run` has the visitor's decisions, `plain` has none."""
    headline, clear = answer(run)
    sizes = dict(zip(PARTS, run.parts))
    missed_new = [m for m in run.missed if not m["known"]]
    return {
        "depth": run.depth,
        "answer": headline,
        "clear": clear,
        "lines": lines(run, len(plain.holds) - len(run.holds)),
        "cost": run.cost,
        "budget": BUDGET,
        "cost_line": cost_line(run),
        "found": round(run.estimate.share * 100) if run.estimate else None,
        "places": [{"id": p, "name": PLACE_NAMES[p], "count": len(run.places[p])} for p in PLACES],
        "total": sum(map(len, run.places.values())),
        "processing": {"collected": store.collected_count, "processed": store.processed_count,
                       "lost": len(run.places["failed"]), "unpacked": len(store.new_files)},
        "holds": [{"family": h.family, "reason": h.reason, "group": h.group, "source": h.source,
                   **file_brief(store, h.fid)} for h in run.holds],
        "parts": [{"name": PART_NAMES[p], "size": sizes[p][0], "sampled": sizes[p][1], "relevant": sizes[p][2]}
                  for p in sizes],
        "sampled": run.sampled,
        "missed": {"total": len(run.missed), "new": len(missed_new),
                   "files": [{**file_brief(store, m["fid"]), "known": m["known"],
                              "why": PART_NAMES[m["part"]]} for m in run.missed[:SHOWN_MISSED]]},
        "search_words": store.search_words,
        "test": scoreboard(store, plain),
        "production": {"files": len(run.places["going"]), "kept": len(run.places["kept"]),
                       "blocked": blocked(run)},
        "lawyer": LAWYER,
    }


def blocked(run: Run) -> str:
    if not run.holds:
        return ""
    return (f"The file cannot be prepared yet: {many(len(run.holds), 'document waits', 'documents wait')} for a "
            "lawyer. Half a set is not offered.")
