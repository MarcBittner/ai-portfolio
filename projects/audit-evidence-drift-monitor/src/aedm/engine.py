from aedm.library import CHANGES, CONTROLS, EXPIRY_WINDOW, FRAMEWORKS, LABELLED, WEEKS, snapshot

BY_ID = {c["id"]: c for c in CONTROLS}
OPS = {"eq": lambda v, lim: v == lim, "le": lambda v, lim: v <= lim, "ge": lambda v, lim: v >= lim}
_CACHE: dict[int, dict] = {}
AUTH_WORDS = ("authorized", "authorised", "authorization", "certified", "certification", "attest", "compliant with")


def _required(c: dict) -> str:
    sym = {"eq": "is", "le": "at most", "ge": "at least"}[c["op"]]
    return f"{c['field']} {sym} {c['limit']}"


def test_resource(c: dict, res: dict) -> tuple[bool, str]:
    """A missing field fails; it is never skipped."""
    if c["field"] not in res:
        return False, "field missing"
    v = res[c["field"]]
    return OPS[c["op"]](v, c["limit"]), str(v)


def evaluate(w: int) -> dict:
    if w in _CACHE:
        return _CACHE[w]
    snap = snapshot(w)
    asof = WEEKS[w]
    results = []
    for c in CONTROLS:
        for res in snap[c["collector"]]:
            ok, observed = test_resource(c, res)
            left = None
            if ok and c.get("aging"):
                left = c["limit"] - res[c["field"]]
            results.append({"control": c["id"], "resource": res["name"], "ok": ok, "observed": observed, "required": _required(c),
                            "change": res.get("change", ""), "days_left": left,
                            "expiring": left is not None and left <= EXPIRY_WINDOW,
                            "evidence": f"EV-{c['collector']}-{asof:%m%d}"})
    out = {"week": w, "as_of": asof.isoformat(), "results": results}
    _CACHE[w] = out
    return out


def control_rows(w: int) -> list[dict]:
    res = evaluate(w)["results"]
    rows = []
    for c in CONTROLS:
        rs = [r for r in res if r["control"] == c["id"]]
        bad = [r for r in rs if not r["ok"]]
        soon = [r for r in rs if r["expiring"]]
        status = "failing" if bad else "expiring" if soon else "passing"
        rows.append({"id": c["id"], "title": c["title"], "owner": c["owner"], "source": c["source"], "maps": c["maps"],
                     "status": status, "resources": len(rs), "failing": [r["resource"] for r in bad],
                     "expiring": [{"resource": r["resource"], "days_left": r["days_left"]} for r in soon],
                     "evidence": rs[0]["evidence"] if rs else ""})
    return rows


def failing_keys(w: int) -> set[tuple[str, str]]:
    return {(r["control"], r["resource"]) for r in evaluate(w)["results"] if not r["ok"]}


def first_seen(w: int, key: tuple[str, str]) -> int:
    """Earliest week of the unbroken run of failures that ends at week w."""
    i = w
    while i > 0 and key in failing_keys(i - 1):
        i -= 1
    return i


def findings(w: int) -> list[dict]:
    out = []
    for r in evaluate(w)["results"]:
        if r["ok"]:
            continue
        fs = first_seen(w, (r["control"], r["resource"]))
        out.append(r | {"title": BY_ID[r["control"]]["title"], "owner": BY_ID[r["control"]]["owner"],
                        "first_seen": WEEKS[fs].isoformat(), "open_days": (WEEKS[w] - WEEKS[fs]).days})
    return out


def clusters(w: int) -> list[dict]:
    """Findings that share one change are one cause; the rest stand alone."""
    groups: dict[str, list[dict]] = {}
    for f in findings(w):
        groups.setdefault(f["change"] or f"{f['control']}/{f['resource']}", []).append(f)
    out = []
    for key, fs in groups.items():
        ch = CHANGES.get(key)
        out.append({"key": key, "change": key if ch else "", "cause": ch["title"] if ch else "No linked change: the value aged or was set long ago",
                    "team": ch["team"] if ch else fs[0]["owner"], "merged": ch["merged"].isoformat() if ch else "",
                    "findings": fs, "controls": sorted({f["control"] for f in fs}), "open_days": max(f["open_days"] for f in fs)})
    return sorted(out, key=lambda c: (-len(c["findings"]), c["key"]))


def drift(w: int) -> dict:
    cur = {r["id"]: r for r in control_rows(w)}
    prev = {r["id"]: r for r in control_rows(w - 1)} if w else {}
    rank = {"passing": 0, "expiring": 1, "failing": 2}
    changes = []
    for cid, r in cur.items():
        p = prev.get(cid)
        if p and rank[r["status"]] != rank[p["status"]]:
            changes.append({"control": cid, "title": r["title"], "from": p["status"], "to": r["status"],
                            "kind": "regressed" if rank[r["status"]] > rank[p["status"]] else "recovered"})
    return {"since": WEEKS[w - 1].isoformat() if w else None, "changes": changes}


def trend() -> list[dict]:
    out = []
    for w in range(len(WEEKS)):
        rows = control_rows(w)
        fs = findings(w)
        out.append({"week": w, "as_of": WEEKS[w].isoformat(), "passing": sum(r["status"] != "failing" for r in rows), "controls": len(rows),
                    "failing": sum(r["status"] == "failing" for r in rows), "expiring": sum(r["status"] == "expiring" for r in rows),
                    "open_findings": len(fs), "mean_open_days": round(sum(f["open_days"] for f in fs) / len(fs), 1) if fs else 0})
    return out


def coverage(w: int) -> dict:
    rows = control_rows(w)
    out = {}
    for fw in FRAMEWORKS:
        rs = [r for r in rows if fw in r["maps"]]
        out[fw] = {"controls": len(rs), "refs": sum(len(r["maps"][fw]) for r in rs), "passing": sum(r["status"] == "passing" for r in rs),
                   "expiring": sum(r["status"] == "expiring" for r in rs), "failing": sum(r["status"] == "failing" for r in rs)}
    manual = [r["id"] for r in rows if r["source"] != "automated"]
    return {"frameworks": out, "automated": len(rows) - len(manual), "manual": manual}


def retrieve(question: str) -> list[str]:
    low = question.lower()
    scores = {}
    for c in CONTROLS:
        s = sum(1 for k in c["kw"] if k in low)
        for refs in c["maps"].values():
            s += sum(3 for r in refs if r.lower() in low)
        if s:
            scores[c["id"]] = s
    top = sorted(scores, key=lambda k: (-scores[k], k))[:3]
    if top:
        best = scores[top[0]]
        top = [t for t in top if scores[t] >= max(1, best - 1)]
    return top


def request_plan(w: int, question: str) -> dict:
    low = question.lower()
    if any(a in low for a in AUTH_WORDS):
        return {"kind": "authorization", "tests": [], "facts": [], "evidence": [],
                "answer": "Test evidence cannot establish a certification or an authorization, so none is claimed. "
                          "Route this to the compliance owner together with the audit report."}
    ids = retrieve(question)
    rows = {r["id"]: r for r in control_rows(w)}
    if not ids:
        return {"kind": "no-evidence", "tests": [], "facts": [], "evidence": [],
                "answer": "No collected evidence covers this request. Route it to the owning team and attach the document by hand."}
    facts, ev = [], []
    res = evaluate(w)["results"]
    for cid in ids:
        r = rows[cid]
        n = r["resources"]
        line = f"[{cid}] {r['title']}: {n - len(r['failing'])} of {n} pass in {r['evidence']} ({WEEKS[w]:%b %d})"
        if r["failing"]:
            line += f"; failing: {', '.join(r['failing'])}"
        if r["expiring"]:
            line += f"; expiring: {r['expiring'][0]['resource']} in {r['expiring'][0]['days_left']} days"
        facts.append(line)
        ev.append({"control": cid, "evidence": r["evidence"], "status": r["status"], "maps": r["maps"],
                   "rows": [x for x in res if x["control"] == cid]})
    return {"kind": "evidence", "tests": ids, "facts": facts, "evidence": ev, "answer": " ".join(facts) + "."}


def selftest() -> list[dict]:
    out = []
    for c in CONTROLS:
        good, bad = {c["field"]: c["good"]}, {c["field"]: c["bad"]}
        out.append({"control": c["id"], "title": c["title"], "passes_good": test_resource(c, good)[0],
                    "fails_bad": not test_resource(c, bad)[0], "fails_missing": not test_resource(c, {})[0]})
        out[-1]["ok"] = out[-1]["passes_good"] and out[-1]["fails_bad"] and out[-1]["fails_missing"]
    return out


def evalset() -> dict:
    rows = []
    for q, kind, want in LABELLED:
        p = request_plan(len(WEEKS) - 1, q)
        hit = set(want) <= set(p["tests"]) and (p["kind"] == "evidence" or not want)
        rows.append({"question": q, "expected": kind, "got": p["kind"], "want": want, "tests": p["tests"],
                     "ok": p["kind"] == kind and hit})
    per = {}
    for r in rows:
        d = per.setdefault(r["expected"], {"n": 0, "ok": 0})
        d["n"] += 1
        d["ok"] += r["ok"]
    return {"rows": rows, "per_class": per, "ok": all(r["ok"] for r in rows)}


def week_index(week: int) -> int:
    if not 0 <= week < len(WEEKS):
        raise ValueError("unknown week")
    return week


