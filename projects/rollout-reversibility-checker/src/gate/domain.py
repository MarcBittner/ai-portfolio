"""Label every step of a ledger node rollout as reversible or one-way, and block an unsafe order."""

from __future__ import annotations

NAME = "rollout-reversibility-checker"
TITLE = "Which steps of this rollout can you take back?"
TAGLINE = "A sequencer rollout, step by step: each step is labelled reversible or one-way, and a plan that takes a one-way step too early is stopped before anyone runs it. A model proposes the labels and the go/no-go; code recomputes them."
INPUT_LABEL = "Rollout plan, in the order it would be run"
PLAN_LABEL = "What the on-call engineer does with this plan"
APPROVE_LABEL = "Record this go/no-go decision (simulated)"
MAX_TOKENS = 380
Rejected = type("Rejected", (Exception,), {})

RULES = {
    "needs-later": "it runs before a step it depends on",
    "unchecked": "it cannot be undone and nothing has been verified before it",
    "no-check-after": "it cannot be undone and no step validates the result afterwards",
}
EFFECTS = {
    "binary": "redeploys a binary; the previous one is kept",
    "config": "changes a setting that can be set back",
    "format": "writes data the previous version cannot read",
    "onchain": "sends a settlement-chain transaction that cannot be withdrawn",
    "delete": "deletes data with no other copy",
    "check": "verifies; changes nothing",
}
ONE_WAY = {"format", "onchain", "delete"}


def _s(i, title, effect, *needs):
    return {"id": i, "title": title, "effect": effect, "needs": list(needs)}


def label(step: dict) -> str:
    if step["effect"] == "check":
        return "check"
    return "one-way" if step["effect"] in ONE_WAY else "reversible"


def _case(cid, title, blurb, steps, guided=False):
    lines = [f"{n}. {s['id']}  {s['title']}: {EFFECTS[s['effect']]}" + (f"; needs {', '.join(s['needs'])} first" if s["needs"] else "") for n, s in enumerate(steps, 1)]
    lines.append("rules: a step is one-way if it writes data the old version cannot read, sends a settlement-chain transaction, or deletes data; block a step that runs before a step it needs, or a one-way step with no check before it or no check after it")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "steps": steps, "body": "\n".join(lines)}


_DEPLOY = _s("s1", "Deploy the new sequencer to the standby", "binary")
_PROVER = _s("s2", "Upgrade the provers so they can read the new block format", "binary")
_REPLAY = _s("s3", "Replay recent blocks on the standby and compare state roots", "check", "s1", "s2")
_FORMAT = _s("s4", "Switch the sequencer to the new block format", "format", "s2", "s3")
_PROOF = _s("s5", "Confirm the first new-format batch proves", "check", "s4")
_KEY = _s("s6", "Update the verifier key on the settlement contract", "onchain", "s5")
_SETTLE = _s("s7", "Confirm the first batch settles under the new key", "check", "s6")

CASES = [
    _case("early-switch", "Format switch scheduled too early", "The plan as drafted: the block format changes second, before the provers can read it.",
          [_DEPLOY, _FORMAT, _PROVER, _REPLAY, _PROOF, _KEY, _SETTLE], guided=True),
    _case("fixed-order", "The same rollout, reordered", "Everything that can be undone goes first, and a check sits on both sides of each one-way step.",
          [_DEPLOY, _PROVER, _REPLAY, _FORMAT, _PROOF, _KEY, _SETTLE]),
    _case("tidy-up", "Cleanup that removes the way back", "Someone deletes the pre-upgrade snapshot before balances have been validated.",
          [_s("t1", "Deploy the new sequencer", "binary"),
           _s("t2", "Delete the pre-upgrade state snapshot", "delete", "t3"),
           _s("t3", "Validate balances and state roots after the upgrade", "check", "t1"),
           _s("t4", "Confirm the sequencer restarts cleanly without the snapshot", "check", "t2")]),
    _case("blind-key", "Contract update with nothing after it", "The verifier key changes on the settlement chain and the plan ends there.",
          [_s("k1", "Rehearse the key change on a test chain", "check"),
           _s("k2", "Update the verifier key on the settlement contract", "onchain", "k1")]),
    _case("config-only", "Timeouts and log level", "Two settings, both of which can be set back.",
          [_s("c1", "Raise the prover job timeout", "config"),
           _s("c2", "Turn on debug logs on the standby", "config")]),
]
ABSTAIN = {"config-only": "every step can be undone and none depends on another; there is nothing to gate"}


def blocked(steps: list[dict]) -> dict:
    pos = {s["id"]: n for n, s in enumerate(steps)}
    checks = [n for n, s in enumerate(steps) if label(s) == "check"]
    out = {}
    for n, s in enumerate(steps):
        why = []
        if any(pos[d] > n for d in s["needs"]):
            why.append("needs-later")
        if label(s) == "one-way":
            if not any(c < n for c in checks):
                why.append("unchecked")
            if not any(c > n for c in checks):
                why.append("no-check-after")
        if why:
            out[s["id"]] = sorted(why)
    return out


def safe_order(steps: list[dict]) -> list[dict]:
    """Dependencies first; among steps that are ready, undoable work, then checks, then one-way."""
    rank = {"reversible": 0, "check": 1, "one-way": 2}
    done: list[dict] = []
    left = list(steps)
    while left:
        have = {s["id"] for s in done}
        ready = [s for s in left if set(s["needs"]) <= have]
        if not ready:
            raise ValueError("steps depend on each other in a loop")
        nxt = min(ready, key=lambda s: rank[label(s)])
        done.append(nxt)
        left.remove(nxt)
    return done


def truth(case: dict) -> dict:
    b = blocked(case["steps"])
    return {"labels": {s["id"]: label(s) for s in case["steps"]}, "blocked": b, "verdict": "no-go" if b else "go"}


def deterministic(case: dict) -> dict | None:
    if case["id"] in ABSTAIN:
        return None
    return truth(case)


def prompt(case: dict) -> tuple[str, str]:
    return ("You review a rollout plan before it runs. Reply with compact JSON only, all keys in double quotes, shaped like this example: "
            '{"labels":{"a1":"reversible","a2":"one-way","a3":"check"},"blocked":{"a2":["unchecked"]},"verdict":"no-go"}. '
            "Use the step ids from the plan. Rule ids: needs-later, unchecked, no-check-after. List only blocked steps under blocked. The verdict is no-go if any step is blocked.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []
    title = {s["id"]: s["title"] for s in case["steps"]}
    effect = {s["id"]: EFFECTS[s["effect"]] for s in case["steps"]}

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    labels, held = p.get("labels"), p.get("blocked")
    chk("every step labelled", isinstance(labels, dict) and set(labels) == set(t["labels"]), f"steps {sorted(t['labels'])}; proposal labels {sorted(labels) if isinstance(labels, dict) else labels!r}")
    for k, v in t["labels"].items():
        chk(f"{k} is {v}: {title[k]}", labels[k] == v, f"it {effect[k]}; proposal says {labels[k]}")
    ok_shape = isinstance(held, dict) and all(isinstance(x, list) for x in held.values())
    got = {k: sorted(str(r) for r in x) for k, x in held.items()} if ok_shape else held
    want = "; ".join(f"{k}: {', '.join(v)}" for k, v in t["blocked"].items()) or "none"
    chk("blocked steps and reasons", ok_shape and got == t["blocked"], f"recomputed: {want}; proposal says {held}")
    chk("go/no-go", p.get("verdict") == t["verdict"], f"{len(t['blocked'])} blocked step(s) gives {t['verdict']}; proposal says {p.get('verdict')}")
    n = sum(1 for v in t["labels"].values() if v == "one-way")
    return {"checks": checks, "summary": f"{t['verdict'].upper()}: {n} one-way step(s), {len(t['blocked'])} blocked"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    steps = case["steps"]
    title = {s["id"]: s["title"] for s in steps}
    held = blocked(steps)
    if not held:
        out = []
        for s in steps:
            how = {"reversible": "reversible, roll back if the next check fails", "one-way": "ONE-WAY, stop and confirm the check before it passed; after this you fix forward", "check": "check, do not continue until it passes"}[label(s)]
            out.append(f"run {s['id']} {s['title']} ({how})")
        return out
    out = [f"do not start: {k} {title[k]} is blocked because " + " and ".join(RULES[r] for r in v) for k, v in held.items()]
    fixed = safe_order(steps)
    left = blocked(fixed)
    if left:
        out += [f"add a step that validates the result of {k} {title[k]}, then run this check again" for k in left]
    else:
        out.append("safe order: " + " then ".join(f"{s['id']}{' (one-way)' if label(s) == 'one-way' else ''}" for s in fixed))
    return out


def _bad(case_id, **change):
    t = truth(next(c for c in CASES if c["id"] == case_id))
    for key, val in change.items():
        t[key] = {**t[key], **val} if isinstance(val, dict) else val
    return t


BAD_PROPOSALS = [
    {"id": "format-called-reversible", "case": "early-switch", "title": "Calls the block format switch reversible",
     "proposal": _bad("early-switch", labels={"s4": "reversible"})},
    {"id": "go-on-bad-order", "case": "early-switch", "title": "Says go on the plan that switches too early",
     "proposal": _bad("early-switch", verdict="go")},
    {"id": "snapshot-delete-allowed", "case": "tidy-up", "title": "Lets the snapshot be deleted before validation",
     "proposal": {**_bad("tidy-up", verdict="go"), "blocked": {}}},
    {"id": "no-check-after-missed", "case": "blind-key", "title": "Approves a contract update nobody validates",
     "proposal": {**_bad("blind-key", verdict="go"), "blocked": {}}},
    {"id": "step-skipped", "case": "fixed-order", "title": "Leaves the contract update out of the review",
     "proposal": {**_bad("fixed-order"), "labels": {k: v for k, v in _bad("fixed-order")["labels"].items() if k != "s6"}}},
]
