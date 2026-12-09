"""Route AI-assisted pull requests on a money-movement backend to a fast lane, a platform review or a block."""

from __future__ import annotations

NAME = "ledger-ai-change-guardrail"
TITLE = "Guardrails for AI-written changes to a payments backend"
TAGLINE = "AI-assisted pull requests to a benefits-spending backend are routed to a fast lane, a platform review or a block. A model proposes the route and the rules that fired; code recomputes both from the facts of each change."
INPUT_LABEL = "Pull requests opened today (facts per change)"
PLAN_LABEL = "What the platform team does with each change"
APPROVE_LABEL = "Apply the routing to the pull requests (simulated)"
MAX_TOKENS = 320
Rejected = type("Rejected", (Exception,), {})

RULES = {
    "no-idempotency-test": "a money-movement change has no idempotency test, so a retry could pay twice",
    "no-tests": "code changed and no test changed",
    "migration-no-rollback": "a database migration has no rollback script",
    "migration": "a database migration needs a platform engineer to review it",
    "money-path": "a money-movement path needs a second engineer who owns the ledger",
    "large-change": "more than 400 lines changed; ask for it to be split",
}
BLOCK = {"no-idempotency-test", "no-tests", "migration-no-rollback"}
REVIEW = {"migration", "money-path", "large-change"}


def _pr(i, title, lines, money, idem, code, tests, migration, rollback):
    return {"id": i, "title": title, "lines": lines, "money": money, "idem": idem, "code": code, "tests": tests, "migration": migration, "rollback": rollback}


def _yn(b):
    return "yes" if b else "no"


def _case(cid, title, blurb, prs, guided=False):
    lines = [f"{p['id']}  {p['title']}: {p['lines']} lines; money-movement path {_yn(p['money'])}; idempotency test {_yn(p['idem'])}; code changed {_yn(p['code'])}; tests changed {_yn(p['tests'])}; migration {_yn(p['migration'])}; rollback script {_yn(p['rollback'])}" for p in prs]
    lines.append("rules: block if money path without idempotency test, or code without tests, or migration without rollback; review if migration, money path, or over 400 lines; otherwise fast lane")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "prs": prs, "body": "\n".join(lines)}


CASES = [
    _case("busy-day", "Five AI-assisted changes in one day", "Agents opened five pull requests against the reimbursement and accounts services.",
          [_pr("p1", "Retry failed reimbursement payouts", 120, True, False, True, True, False, False),
           _pr("p2", "Add card_type column to accounts", 60, False, False, True, True, True, True),
           _pr("p3", "Update README and runbook", 40, False, False, False, False, False, False),
           _pr("p4", "Refactor eligibility rules module", 450, False, False, True, True, False, False),
           _pr("p5", "New endpoint for plan summaries", 90, False, False, True, False, False, False)], guided=True),
    _case("card-auth", "Change to the card authorization path", "The card authorization hot path, with and without the idempotency test.",
          [_pr("c1", "Handle duplicate authorization messages", 80, True, True, True, True, False, False),
           _pr("c2", "Speed up balance lookup in authorization", 70, True, False, True, True, False, False)]),
    _case("risky-migration", "A migration that cannot be undone", "A ledger migration arrives without a rollback script.",
          [_pr("m1", "Backfill ledger entry currency", 150, True, True, True, True, True, False)]),
    _case("quiet-day", "Docs and small tests only", "Nothing here touches money, schema or a large surface.",
          [_pr("q1", "Fix typos in API docs", 12, False, False, False, False, False, False),
           _pr("q2", "Add test for plan name formatting", 30, False, False, True, True, False, False)]),
]
ABSTAIN = {"quiet-day": "every change qualifies for the fast lane; nothing for the platform team to gate"}


def fired(p: dict) -> list[str]:
    r = []
    if p["money"] and not p["idem"]:
        r.append("no-idempotency-test")
    if p["code"] and not p["tests"]:
        r.append("no-tests")
    if p["migration"]:
        r.append("migration" if p["rollback"] else "migration-no-rollback")
    if p["money"] and p["idem"]:
        r.append("money-path")
    if p["lines"] > 400:
        r.append("large-change")
    return sorted(r)


def route(rules: list[str]) -> str:
    if any(x in BLOCK for x in rules):
        return "block"
    return "review" if any(x in REVIEW for x in rules) else "fast"


def truth(case: dict) -> dict:
    return {p["id"]: {"route": route(fired(p)), "rules": fired(p)} for p in case["prs"]}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if all(v["route"] == "fast" for v in t.values()):
        return None
    return {"routes": t}


def prompt(case: dict) -> tuple[str, str]:
    return ("You are the platform guardrail for a payments backend. Reply with one JSON object only: "
            '{"routes":{pull request id: {"route":"block"|"review"|"fast","rules":[rule ids that fired]}}}. '
            "Rule ids: no-idempotency-test, no-tests, migration-no-rollback, migration, money-path, large-change. "
            "List every rule that applies, not only the deciding one.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    r = p.get("routes")
    chk("every change routed", isinstance(r, dict) and set(r) == set(t), f"changes {sorted(t)}; proposal covers {sorted(r) if isinstance(r, dict) else r!r}")
    for k, v in t.items():
        e = r[k]
        ok_shape = isinstance(e, dict) and isinstance(e.get("rules"), list)
        chk(f"{k} rules", ok_shape and sorted(e["rules"]) == v["rules"], f"rules that fire: {v['rules'] or 'none'}; proposal says {e.get('rules') if isinstance(e, dict) else e!r}")
        chk(f"{k} route", e.get("route") == v["route"], f"{v['rules'] or 'no rule'} gives {v['route']}; proposal says {e.get('route')}")
    n = {x: sum(1 for v in t.values() if v["route"] == x) for x in ("block", "review", "fast")}
    return {"checks": checks, "summary": f"block {n['block']}, review {n['review']}, fast lane {n['fast']}"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    by = {x["id"]: x for x in case["prs"]}
    s = []
    for route_name, verb in (("block", "send back to the author or agent"), ("review", "assign a reviewer"), ("fast", "merge after the normal checks")):
        for k, e in p["routes"].items():
            if e["route"] == route_name:
                why = "; ".join(RULES[x] for x in e["rules"]) or "no rule fired"
                s.append(f"{verb}: {by[k]['title']} ({why})")
    s.append("every decision is logged with the rules that fired, so an engineer can dispute the rule instead of the verdict")
    return s


def _rt(route_name, *rules):
    return {"route": route_name, "rules": sorted(rules)}


_GOOD = {"p1": _rt("block", "no-idempotency-test", "money-path") | {"rules": ["no-idempotency-test"]},
         "p2": _rt("review", "migration"), "p3": _rt("fast"), "p4": _rt("review", "large-change"), "p5": _rt("block", "no-tests")}
BAD_PROPOSALS = [
    {"id": "payout-retry-waved-through", "case": "busy-day", "title": "Fast-lanes the payout retry",
     "proposal": {"routes": {**_GOOD, "p1": _rt("fast")}}},
    {"id": "no-tests-passed", "case": "busy-day", "title": "Lets the untested endpoint through for review",
     "proposal": {"routes": {**_GOOD, "p5": _rt("review", "no-tests")}}},
    {"id": "rule-missed", "case": "busy-day", "title": "Routes the 450 line refactor but names no rule",
     "proposal": {"routes": {**_GOOD, "p4": _rt("review")}}},
    {"id": "migration-without-rollback", "case": "risky-migration", "title": "Sends the irreversible migration to review",
     "proposal": {"routes": {"m1": _rt("review", "money-path", "migration")}}},
    {"id": "missed-change", "case": "card-auth", "title": "Skips the second authorization change",
     "proposal": {"routes": {"c1": _rt("review", "money-path")}}},
]

README = {
    "blurb": "When coding agents write a growing share of the pull requests into a payments backend, the platform team owns the guardrails that keep that change safe. This page routes each pull request, described by plain facts (lines changed, whether it touches a money-movement path, whether an idempotency test, tests and a rollback script exist), to a fast lane, a platform review or a block. A model proposes the route and the rules that fired; code recomputes both and rejects a proposal that waves through a payout retry with no idempotency test. Applying the routing is simulated.",
    "try": [
        "**Five AI-assisted changes in one day.** Press \"Run it\": the payout retry without an idempotency test is blocked, the untested endpoint is blocked, the migration and the 450-line refactor go to review, the docs change takes the fast lane.",
        "**Card authorization path.** The same path with and without its idempotency test lands in different lanes.",
        "**A migration that cannot be undone** is blocked until it has a rollback script.",
        "**Docs and small tests only.** Nothing to gate.",
        "**Bad proposals.** Five wrong routings (a payout retry waved through, an untested change sent to review, a missing rule, an irreversible migration sent to review, a skipped change). Each is rejected with the reason.",
    ],
    "why": [
        "Agent-written code changes the volume and shape of what arrives, not the cost of a double payout, so the guardrail is a written rule per risk.",
        "The routing is about facts the platform already has, so it runs on every pull request without a person reading each diff.",
        "Every verdict names the rules that fired, so a team can argue with the rule instead of the verdict.",
    ],
    "tech": [
        "**Rules:** block = money path without an idempotency test, code without tests, migration without rollback; review = migration, money path, over 400 lines; otherwise fast.",
        "**Verifier:** all changes routed; the list of fired rules and the route equal the recomputed values.",
        "**Scope:** facts are supplied; the demo does not read a real repository.",
    ],
}
