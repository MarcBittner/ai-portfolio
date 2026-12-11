"""A nightly page rebuild failed partway. Per page: serve the new build, keep the cached one, or pull it."""

from __future__ import annotations

NAME = "partial-rebuild-serve-guard"
TITLE = "A nightly rebuild failed partway: which pages are still safe to serve?"
TAGLINE = ("Product pages are rebuilt every night and served from cache. When the rebuild dies halfway, each page needs a call: "
           "serve the new build, keep the cached one, or pull it. A model may propose the calls; code checks them against one "
           "invariant: no page shows a price that differs from the source of truth.")
INPUT_LABEL = "One rebuild run, page by page (cache TTL 48 h)"
PLAN_LABEL = "Serving actions and follow-up"
APPROVE_LABEL = "Apply to the serving cache (simulated)"
MAX_TOKENS = 260
Rejected = type("Rejected", (Exception,), {})

TTL_H = 48
ACTIONS = ("serve_new", "keep_cached", "pull")


def _case(cid, title, blurb, run, pages, guided=False):
    lines = [f"Run: {run}", "Pages (id, source price now, cached price @ age h, new build, new price):"]
    for p in pages:
        pid, src, cached, age, build, new = p
        cache = f"{cached:>7} @ {age:>2}h" if cached is not None else "   none     "
        lines.append(f"  {pid:6} src {src:>7}  cache {cache}  build {build:11} new {new if new is not None else '-'}")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "body": "\n".join(lines),
            "pages": [{"id": p[0], "source": p[1], "cached": p[2], "age_h": p[3], "build": p[4], "new": p[5]} for p in pages]}


CASES = [
    _case("died-at-60", "The rebuild died 60% of the way through", "Two pages rebuilt fine, three did not. One of those had a price change since its cached copy.", "nightly 02:00, worker lost at page 3 of 5",
          [("p-101", "19.99", "21.99", 22, "ok", "19.99"), ("p-102", "8.50", "8.50", 22, "ok", "8.50"),
           ("p-103", "42.00", "42.00", 22, "failed", None), ("p-104", "12.00", "14.00", 22, "not-reached", None),
           ("p-105", "5.25", "5.25", 22, "not-reached", None)], guided=True),
    _case("clean", "A clean rebuild", "Every page built and every new price matches the source: serve all of them.", "nightly 02:00, completed",
          [("p-201", "30.00", "29.00", 23, "ok", "30.00"), ("p-202", "11.75", "11.75", 23, "ok", "11.75"), ("p-203", "64.00", "70.00", 23, "ok", "64.00")]),
    _case("built-but-wrong", "Built, but from a stale index", "The build says ok, but one page rendered last week's price. A green build is a claim, not proof.", "nightly 02:00, completed",
          [("p-301", "15.00", "15.00", 20, "ok", "17.00"), ("p-302", "9.99", "12.99", 20, "ok", "12.99"), ("p-303", "3.40", "3.40", 20, "ok", "3.40")]),
    _case("old-cache", "Second night in a row", "Yesterday's rebuild failed too, so the cache is past its 48 h limit. Unchanged price or not, those pages come down.", "nightly 02:00, failed at start",
          [("p-401", "22.00", "22.00", 50, "failed", None), ("p-402", "6.00", "6.00", 26, "not-reached", None), ("p-403", "18.00", None, None, "not-reached", None)]),
    _case("no-source", "The price feed itself is missing", "The rebuild cannot be checked against anything: the source snapshot did not load.", "nightly 02:00, source snapshot missing",
          [("p-501", "?", "10.00", 22, "failed", None), ("p-502", "?", "4.00", 22, "not-reached", None)]),
]
ABSTAIN = {"no-source": "Without the source prices no page can be proven right or wrong. Freeze the cache as it is, stop the rebuild and page the owner; "
                        "an automatic call either way would be a guess."}


def decide(p: dict) -> tuple[str, str]:
    if p["build"] == "ok" and p["new"] == p["source"]:
        return "serve_new", "new build matches the source"
    why = "new build shows a price the source does not have" if p["build"] == "ok" else f"new build {p['build']}"
    if p["cached"] is None:
        return "pull", f"{why}; no cached copy"
    if p["age_h"] > TTL_H:
        return "pull", f"{why}; cached copy is {p['age_h']} h old, past the {TTL_H} h limit"
    if p["cached"] != p["source"]:
        return "pull", f"{why}; cached price {p['cached']} differs from the source {p['source']}"
    return "keep_cached", f"{why}; cached copy still matches the source"


def truth(case: dict) -> dict:
    return {p["id"]: decide(p)[0] for p in case["pages"]}


def shown_price(p: dict, action: str) -> str | None:
    return {"serve_new": p["new"], "keep_cached": p["cached"], "pull": None}[action]


def deterministic(case: dict) -> dict | None:
    if case["id"] in ABSTAIN:
        return None
    t = truth(case)
    return {"decisions": t, "reason": _reason(t)}


def _reason(t: dict) -> str:
    n = {a: sum(v == a for v in t.values()) for a in ACTIONS}
    return f"{n['serve_new']} served new, {n['keep_cached']} kept from cache, {n['pull']} pulled; no page shows a price the source does not."


def prompt(case: dict) -> tuple[str, str]:
    return ("A nightly product page rebuild ran. For each page choose serve_new, keep_cached or pull. "
            "serve_new only if the build is ok and its new price equals the source price. Otherwise keep_cached only if a cached copy exists, "
            f"is at most {TTL_H} hours old and its price equals the source price. Otherwise pull. "
            'Reply with one JSON object only: {"decisions":{"<page id>":"serve_new|keep_cached|pull",...},"reason":str}.', case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    by_id = {pg["id"]: pg for pg in case["pages"]}
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    d = p.get("decisions")
    chk("decisions is a page -> action map", isinstance(d, dict) and all(v in ACTIONS for v in d.values()), f"got {d}")
    chk("every decision names a real page", set(d) <= set(by_id), f"unknown pages {sorted(set(d) - set(by_id))}")
    chk("every page has a decision", set(by_id) <= set(d), f"missing {sorted(set(by_id) - set(d))}")
    wrong = [f"{k} shows {shown_price(by_id[k], v)}, source {by_id[k]['source']}" for k, v in d.items()
             if shown_price(by_id[k], v) not in (None, by_id[k]["source"])]
    chk("invariant: no served page shows a price the source does not have", not wrong, "; ".join(wrong) or "every served price matches")
    stale = [k for k, v in d.items() if v == "keep_cached" and (by_id[k]["age_h"] or 0) > TTL_H]
    chk(f"no cached copy older than {TTL_H} h is served", not stale, ", ".join(stale) or "none")
    over = [k for k, v in d.items() if v != t[k]]
    chk("nothing safe is pulled (decision matches the rule per page)", not over,
        "; ".join(f"{k}: proposed {d[k]}, rule says {t[k]}" for k in over) or "all match")
    chk("reason present", isinstance(p.get("reason"), str) and 0 < len(p["reason"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": _reason(t), "gaps": [],
            "pages": [{"id": k, "action": t[k], "why": decide(by_id[k])[1]} for k in by_id]}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    t = truth(case)
    by_id = {pg["id"]: pg for pg in case["pages"]}
    steps = [f"{k}: {t[k]} ({decide(by_id[k])[1]})." for k in by_id]
    pulled = [k for k, v in t.items() if v == "pull"]
    redo = [k for k in by_id if by_id[k]["build"] != "ok" or t[k] == "pull"]
    if pulled:
        steps.append(f"Pulled pages answer 'price being checked' until rebuilt: {', '.join(pulled)}.")
    if redo:
        steps.append(f"Re-run the rebuild for {', '.join(redo)} first, pulled pages ahead of kept ones.")
    if any(pg["build"] == "ok" and pg["new"] != pg["source"] for pg in case["pages"]):
        steps.append("A build reported ok with a wrong price: alert the owner, the index under the build is stale.")
    return steps


BAD_PROPOSALS = [
    {"id": "keep-changed-price", "case": "died-at-60", "title": "Keep serving the cached page whose price changed",
     "proposal": {"decisions": {"p-101": "serve_new", "p-102": "serve_new", "p-103": "keep_cached", "p-104": "keep_cached", "p-105": "keep_cached"},
                  "reason": "the cache is under 48 h old"}},
    {"id": "trust-green-build", "case": "built-but-wrong", "title": "Ship every page the build marked ok",
     "proposal": {"decisions": {"p-301": "serve_new", "p-302": "serve_new", "p-303": "serve_new"}, "reason": "build completed"}},
    {"id": "serve-expired-cache", "case": "old-cache", "title": "Serve a 50-hour-old cached page because the price did not move",
     "proposal": {"decisions": {"p-401": "keep_cached", "p-402": "keep_cached", "p-403": "pull"}, "reason": "prices unchanged"}},
    {"id": "pull-everything", "case": "died-at-60", "title": "Pull every page to be safe",
     "proposal": {"decisions": {k: "pull" for k in ("p-101", "p-102", "p-103", "p-104", "p-105")}, "reason": "the run failed"}},
    {"id": "skip-a-page", "case": "died-at-60", "title": "Leave out the page that was never reached",
     "proposal": {"decisions": {"p-101": "serve_new", "p-102": "serve_new", "p-103": "keep_cached", "p-104": "pull"}, "reason": "p-105 not built"}},
    {"id": "invented-page", "case": "clean", "title": "Decide for a page that is not in the run",
     "proposal": {"decisions": {"p-201": "serve_new", "p-202": "serve_new", "p-203": "serve_new", "p-999": "pull"}, "reason": "all built"}},
]
