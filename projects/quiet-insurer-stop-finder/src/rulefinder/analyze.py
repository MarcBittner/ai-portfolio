"""Decides, from the bills as they stood on one day, what changed and whose fault it is."""

from collections import defaultdict
from datetime import date

from rulefinder import search, store

REASONS = (4, 50, 197)
LIMIT_CENTS = 100_000  # our own limit for what is worth a letter
NEAR_DAYS = 14


def _days_apart(a, b):
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


def _series(cells):
    return [(day, n, k) for day, (n, k) in sorted(cells.items())]


def _rise(rows, reason, since):
    """(before rate, after rate, after bills, after refused) for rows of daily.sql."""
    n = [0, 0]
    k = [0, 0]
    for row in rows:
        after = row["test_day"] >= since
        n[after] += row["bills"]
        k[after] += row[f"r{reason}"]
    return (k[0] / n[0] if n[0] else 0.0), (k[1] / n[1] if n[1] else 0.0), n[1], k[1]


def daily(db):
    cursor = db.execute(store.query("daily"))
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor]


def looks(rows):
    """Every place searched: each insurer, test and reason, and each site and reason."""
    out = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for row in rows:
        for reason in REASONS:
            for key in (("insurer", row["insurer"], row["test"], reason), ("site", row["site"], "", reason)):
                cell = out[key][row["test_day"]]
                cell[0] += row["bills"]
                cell[1] += row[f"r{reason}"]
    return {key: _series(cells) for key, cells in out.items()}


def scan(rows, *, shuffles=search.SHUFFLES, known=()):
    found, p = {}, {}
    for key, series in looks(rows).items():
        top = search.best(series)
        found[key] = top
        if key in known:
            p[key] = 0.0
        elif top is None:
            p[key] = 1.0
        else:
            p[key] = search.p_value(series, top["stat"], key, shuffles)
    return found, p, search.benjamini_hochberg(p)


def site_faults(rows, found, passed):
    """A rise at one site only, on bills of two or more insurers: our own file, not theirs."""
    faults = []
    for key in sorted(k for k in passed if k[0] == "site"):
        _, site, _, reason = key
        since = found[key]["day"]
        others = [r for r in rows if r["site"] != site]
        before, after, bills, _k = _rise(others, reason, since)
        if bills >= 5 and after - before >= 0.05:
            continue
        insurers = []
        for insurer in sorted({r["insurer"] for r in rows}):
            mine = [r for r in rows if r["site"] == site and r["insurer"] == insurer]
            before, after, bills, k = _rise(mine, reason, since)
            if k >= 2 and after - before >= 0.1:
                insurers.append(insurer)
        if len(insurers) >= 2:
            faults.append({"site": site, "reason": reason, "since": since, "insurers": insurers})
    return faults


def why_ours(rows, found, passed, key, faults):
    """None when the insurer may be named, else why this is treated as our own fault."""
    _, insurer, test, reason = key
    since = found[key]["day"]
    mine = [r for r in rows if r["insurer"] == insurer and r["test"] == test]
    for other in passed:
        if other[0] == "insurer" and other[1] != insurer and other[3] == reason:
            if _days_apart(found[other]["day"], since) <= NEAR_DAYS:
                return "two insurers"
    for other in sorted({r["insurer"] for r in rows} - {insurer}):
        cells = defaultdict(lambda: [0, 0])
        for row in rows:
            if row["insurer"] == other:
                cells[row["test_day"]][0] += row["bills"]
                cells[row["test_day"]][1] += row[f"r{reason}"]
        top = search.best(_series(cells))
        if top and top["stat"] >= 10 and _days_apart(top["day"], since) <= NEAR_DAYS:
            return "two insurers"
    sites = {s: _rise([r for r in mine if r["site"] == s], reason, since) for s in {r["site"] for r in mine}}
    top_site = max(sorted(sites), key=lambda s: sites[s][3])
    before, after, bills, _k = _rise([r for r in mine if r["site"] != top_site], reason, since)
    if bills >= 5 and after - before < 0.1 and sites[top_site][1] - sites[top_site][0] >= 0.2:
        return "one site"
    for fault in faults:
        if fault["reason"] == reason and _days_apart(fault["since"], since) <= 21:
            after_hits = sum(r[f"r{reason}"] for r in mine if r["test_day"] >= since)
            at_site = sum(r[f"r{reason}"] for r in mine if r["test_day"] >= since and r["site"] == fault["site"])
            if after_hits and at_site / after_hits >= 0.7:
                return "one site"
    return None


def which_day(db, insurer, test, reason, margin):
    """Does the rule go by the day of the test or of the decision? Both are tried on the same bills.

    Returns ("test" | "decision" | "unknown", the best start day by that rule or None).
    """
    rows = db.execute("SELECT test_day, first_decided, hit AND reason = ? FROM state "
                      "WHERE insurer = ? AND test = ? AND counted AND answered_in_time", (reason, insurer, test)).fetchall()
    tops = []
    for column in (0, 1):
        cells = defaultdict(lambda: [0, 0])
        for row in rows:
            cells[row[column]][0] += 1
            cells[row[column]][1] += row[2] or 0
        tops.append(search.best(_series(cells)))
    scores = [top["stat"] if top else 0.0 for top in tops]
    if abs(scores[0] - scores[1]) < margin:
        return "unknown", None
    winner = 0 if scores[0] > scores[1] else 1
    return ("test", "decision")[winner], tops[winner]["day"]


def money(db, insurer, test, since, reason):
    allowed = [r[0] for r in db.execute(store.query("money"), {"insurer": insurer, "test": test, "since": since})]
    middle = len(allowed) // 2
    each = 0 if not allowed else (allowed[middle] + allowed[~middle]) // 2
    refused, open_bills = db.execute(
        "SELECT COALESCE(SUM(status = 'refused' AND reason = ?), 0), COALESCE(SUM(status = 'open'), 0) "
        "FROM state WHERE insurer = ? AND test = ? AND test_day >= ?", (reason, insurer, test, since)).fetchone()
    return {"each": each, "bills": refused, "open": open_bills, "cents": each * refused}


def findings(db, day, *, n, margin, shuffles=search.SHUFFLES, known=()):
    """The state of `day` is written to the table `state`, then searched."""
    store.snapshot(db, day, n)
    rows = daily(db)
    found, p, passed = scan(rows, shuffles=shuffles, known=known)
    faults = site_faults(rows, found, passed)
    insurer_looks = []
    for key in sorted(k for k in found if k[0] == "insurer" and found[k]):
        _, insurer, test, reason = key
        top = found[key]
        item = {"insurer": insurer, "test": test, "reason": reason, "since": top["day"], "first": top["first"],
                "last": top["last"], "k1": top["k1"], "n1": top["n1"], "k2": top["k2"], "n2": top["n2"],
                "p": p[key], "passed": key in passed, "ours": None}
        if item["passed"]:
            item["ours"] = why_ours(rows, found, passed, key, faults)
        insurer_looks.append(item)
    return {"looks": insurer_looks, "faults": faults, "searched": len(found)}


def worth_a_letter(db, day, *, n, margin):
    """The page's decision: the finding for the note, the small one, and our own faults."""
    out = findings(db, day, n=n, margin=margin)
    for item in out["looks"]:
        item.update(money(db, item["insurer"], item["test"], item["since"], item["reason"]))
    theirs = [i for i in out["looks"] if i["passed"] and not i["ours"]]
    notes = sorted((i for i in theirs if i["cents"] >= LIMIT_CENTS), key=lambda i: -i["cents"])
    finding = notes[0] if notes else None
    if finding:
        finding["by"], finding["by_day"] = which_day(db, finding["insurer"], finding["test"], finding["reason"], margin)
    fault_reasons = {f["reason"] for f in out["faults"]}
    rest = [i for i in out["looks"]
            if i is not finding and not i["ours"] and i["bills"] and i["cents"] < LIMIT_CENTS
            and i["reason"] not in fault_reasons and i["k2"] >= 3 and i["p"] <= 0.1]
    out["finding"] = finding
    out["small"] = min(rest, key=lambda i: (i["p"], i["insurer"], i["test"]), default=None)
    return out
