import re
from datetime import date, timedelta

from gct.library import BY_ID, DUE, FAMILIES, FEDRAMP_MODERATE, REFS, SCENARIOS, TESTS

AS_OF = date(2026, 12, 8)
SCENARIO = {s["id"]: s for s in SCENARIOS}
MAX_WAIVER_DAYS = 90


def check(test: dict, res: dict) -> tuple[bool, object]:
    """Evaluate one declarative test against one resource. A missing field fails."""
    if test["field"] not in res:
        return False, "missing"
    v, want, op = res[test["field"]], test["value"], test["op"]
    ok = {"eq": lambda: v == want, "true": lambda: v is True, "false": lambda: v is False,
          "gte": lambda: isinstance(v, (int, float)) and v >= want,
          "lte": lambda: isinstance(v, (int, float)) and v <= want}[op]()
    return bool(ok), v


def requirement_text(test: dict) -> str:
    sym = {"eq": "=", "gte": ">=", "lte": "<="}
    want = test["op"] if test["op"] in ("true", "false") else f"{sym[test['op']]} {test['value']}"
    return f"{test['field']} must be {want}"


def applicable(test: dict, profile: str) -> bool:
    return test["profile"] in (None, profile)


def run_tests(resources: list[dict], profile: str) -> list[dict]:
    out = []
    for t in TESTS:
        if not applicable(t, profile):
            continue
        for r in (x for x in resources if x["type"] == t["type"]):
            ok, observed = check(t, r)
            out.append({"test": t["id"], "resource": r["id"], "ok": ok, "observed": observed,
                        "required": requirement_text(t), "sev": t["sev"]})
    return out


def _active(waivers: list[dict], test: str, resource: str) -> dict | None:
    return next((w for w in waivers if w["test"] == test and w["resource"] == resource and w["expires"] >= AS_OF.isoformat()), None)


def gate(results: list[dict], waivers: list[dict]) -> dict:
    """CI gate: high and medium failures block unless a live waiver covers that exact test and resource."""
    blocking, waived = [], []
    for r in results:
        if r["ok"]:
            continue
        w = _active(waivers, r["test"], r["resource"])
        if w:
            waived.append({**r, "waiver": w})
        elif r["sev"] in ("high", "med"):
            blocking.append(r)
    passed = not blocking
    return {"passed": passed, "exit_code": 0 if passed else 1, "blocking": blocking, "waived": waived,
            "log": _log(results, blocking, waived, passed)}


def _log(results, blocking, waived, passed) -> list[str]:
    n_ok = sum(r["ok"] for r in results)
    lines = [f"grc-gate: {len(results)} checks, {n_ok} passed, {len(results) - n_ok} failed, {len(waived)} waived"]
    lines += [f"  FAIL [{r['test']}] {r['resource']}: {r['required']} (observed {r['observed']}) severity={r['sev']}" for r in blocking]
    lines += [f"  WAIVED [{w['test']}] {w['resource']} until {w['waiver']['expires']} by {w['waiver']['reviewer']}" for w in waived]
    lines.append("grc-gate: " + ("PASS (exit 0), promotion may continue" if passed else f"BLOCKED (exit 1), {len(blocking)} blocking"))
    return lines


def requirements(results: list[dict], waivers: list[dict], profile: str) -> list[dict]:
    by_test: dict[str, list[dict]] = {}
    for r in results:
        by_test.setdefault(r["test"], []).append(r)
    out = []
    for fw, refs in REFS.items():
        for ref, title in refs.items():
            tests = [t["id"] for t in TESTS if ref in t["maps"].get(fw, []) and applicable(t, profile) and t["id"] in by_test]
            if not tests:
                out.append({"fw": fw, "ref": ref, "title": title, "status": "manual", "tests": []})
                continue
            bad = [r for t in tests for r in by_test[t] if not r["ok"]]
            if not bad:
                status = "passing"
            elif all(_active(waivers, r["test"], r["resource"]) for r in bad):
                status = "waived"
            else:
                status = "failing"
            out.append({"fw": fw, "ref": ref, "title": title, "status": status, "tests": tests})
    return out


def coverage(reqs: list[dict]) -> dict:
    cov = {}
    for fw in REFS:
        rows = [r for r in reqs if r["fw"] == fw]
        cnt = {s: sum(r["status"] == s for r in rows) for s in ("passing", "waived", "failing", "manual")}
        cov[fw] = {"total": len(rows), **cnt}
    return cov


def fedramp_view(reqs: list[dict]) -> list[dict]:
    fam: dict[str, dict] = {}
    for r in (x for x in reqs if x["fw"] == "NIST 800-53" and x["ref"] in FEDRAMP_MODERATE):
        f = fam.setdefault(r["ref"].split("-")[0], {"family": r["ref"].split("-")[0], "name": FAMILIES[r["ref"].split("-")[0]],
                                                     "passing": 0, "waived": 0, "failing": 0, "manual": 0, "refs": []})
        f[r["status"]] += 1
        f["refs"].append(r["ref"])
    return sorted(fam.values(), key=lambda f: f["family"])


def evaluate(scn_id: str, waivers: list[dict] | None = None) -> dict:
    s = SCENARIO[scn_id]
    waivers = waivers or []
    results = run_tests(s["resources"], s["profile"])
    reqs = requirements(results, waivers, s["profile"])
    return {"scenario": scn_id, "title": s["title"], "profile": s["profile"], "results": results,
            "gate": gate(results, waivers), "requirements": reqs, "coverage": coverage(reqs), "fedramp": fedramp_view(reqs)}


def failing_findings(run: dict) -> list[dict]:
    out = []
    for r in run["results"]:
        if r["ok"]:
            continue
        t = BY_ID[r["test"]]
        out.append({**r, "title": t["title"], "owner": t["owner"], "due_days": DUE[t["sev"]],
                    "maps": t["maps"], "due": (AS_OF + timedelta(days=DUE[t["sev"]])).isoformat()})
    order = {"high": 0, "med": 1, "low": 2}
    return sorted(out, key=lambda f: (order[f["sev"]], f["test"], f["resource"]))


def new_waiver(test: str, resource: str, reason: str, days: int, reviewer: str) -> dict:
    return {"test": test, "resource": resource, "reason": reason, "reviewer": reviewer,
            "expires": (AS_OF + timedelta(days=min(max(days, 1), MAX_WAIVER_DAYS))).isoformat()}


def _fixtures(t: dict) -> tuple[dict, dict]:
    """A compliant and a non-compliant resource built from the test's own threshold."""
    f, v = t["field"], t["value"]
    good, bad = {"type": t["type"], "id": "good"}, {"type": t["type"], "id": "bad"}
    if t["op"] == "eq":
        good[f], bad[f] = v, "none"
    elif t["op"] in ("true", "false"):
        good[f], bad[f] = t["op"] == "true", t["op"] != "true"
    elif t["op"] == "gte":
        good[f], bad[f] = v, round(v - (1 if v >= 2 else 0.1), 2)
    else:
        good[f], bad[f] = v, v + 1
    return good, bad


def selftest() -> list[dict]:
    """Test the tests: each must pass a compliant fixture, fail a non-compliant one, and fail on a missing field."""
    out = []
    for t in TESTS:
        good, bad = _fixtures(t)
        missing = {"type": t["type"], "id": "missing"}
        g, b, m = check(t, good)[0], check(t, bad)[0], check(t, missing)[0]
        out.append({"test": t["id"], "title": t["title"], "passes_good": g, "fails_bad": not b, "fails_missing": not m,
                    "ok": g and not b and not m})
    return out


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def retrieve(question: str, profile: str) -> list[str]:
    """Tests whose keywords appear in the question, best match first."""
    q = " " + " ".join(words(question)) + " "
    scored = []
    for t in TESTS:
        if not applicable(t, profile):
            continue
        hits = sum(1 for k in t["keywords"] if k in q)
        if hits:
            scored.append((-hits, t["id"]))
    return [tid for _, tid in sorted(scored)][:4]

