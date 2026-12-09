"""Turns a problem statement plus labelled example results into a visual-inspection workflow, and asks for more examples when it cannot."""

from __future__ import annotations

NAME = "vision-workflow-spec-builder"
TITLE = "Vision workflow spec builder"
TAGLINE = "A user describes an inspection problem and supplies example parts with a detector score and a human label. An agent proposes a multi-step workflow with a review threshold; code recomputes the threshold and the review load from the examples, and asks for more examples instead of guessing when they are not enough."
INPUT_LABEL = "Problem statement and example data"
PLAN_LABEL = "What the platform does next"
APPROVE_LABEL = "Deploy workflow (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})
ABSTAIN: dict = {}

STEPS = ["ingest_images", "detect_defects", "apply_threshold", "route_to_review", "write_audit_log"]
MIN_DEFECT_EXAMPLES = 3


def _case(cid, title, blurb, problem, limit, examples, guided=False):
    rows = "   ".join(f"{c}:{h}" for c, h in examples)
    body = (f"problem: {problem}\nrequirement: no defective part may pass unreviewed; review load at most {limit}% of parts\n"
            f"examples (detector defect score 0-100 : human label), {len(examples)} parts:\n{rows}")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "limit": limit, "examples": [list(e) for e in examples], "body": body}


CASES = [
    _case("bottle-cap-scratches", "Scratches on bottle caps", "Enough labelled examples, review load within budget.", "Flag scratched caps on the filling line.", 40,
          [(3, "ok"), (8, "ok"), (12, "ok"), (15, "ok"), (22, "ok"), (30, "ok"), (41, "ok"), (62, "ok"), (58, "defect"), (71, "defect"), (90, "defect")], guided=True),
    _case("weld-seam-porosity", "Porosity in weld seams", "Defect scores overlap with good parts, so the review band is wide.", "Find porous welds on chassis rails.", 60,
          [(5, "ok"), (9, "ok"), (14, "ok"), (20, "ok"), (28, "ok"), (33, "ok"), (36, "ok"), (40, "ok"), (52, "ok"), (35, "defect"), (48, "defect"), (77, "defect"), (91, "defect")]),
    _case("no-defect-examples", "Only good parts supplied", "The user gave no defective example, so no threshold can be justified.", "Catch cracked ceramic tiles.", 30,
          [(2, "ok"), (4, "ok"), (7, "ok"), (9, "ok"), (11, "ok"), (14, "ok")]),
    _case("tight-review-budget", "Review budget too small for the data", "Same weld data, but the user allows only 20% review.", "Find porous welds on chassis rails.", 20,
          [(5, "ok"), (9, "ok"), (14, "ok"), (20, "ok"), (28, "ok"), (33, "ok"), (36, "ok"), (40, "ok"), (52, "ok"), (35, "defect"), (48, "defect"), (77, "defect"), (91, "defect")]),
    _case("unsure-labels", "Some examples are unlabelled", "One example is marked unsure by the annotator.", "Detect label misprints on vials.", 40,
          [(4, "ok"), (10, "ok"), (18, "ok"), (25, "unsure"), (60, "defect"), (72, "defect"), (88, "defect")]),
    _case("single-defect-example", "Just one defective example", "A threshold can be set, but on thin evidence.", "Detect missing screws on housings.", 40,
          [(6, "ok"), (10, "ok"), (17, "ok"), (21, "ok"), (30, "ok"), (70, "ok"), (66, "defect"), (12, "ok")]),
]


def truth(c: dict) -> dict:
    ex = c["examples"]
    defects = [s for s, h in ex if h == "defect"]
    rules = []
    if any(h not in ("ok", "defect") for _, h in ex):
        rules.append("R2_unlabelled_examples")
    if not defects:
        rules.append("R1_no_defect_examples")
    if rules:
        return {"decision": "ask_for_examples", "rules": sorted(rules), "threshold": None, "review_load_pct": None, "steps": []}
    t = min(defects)
    load = round(100 * sum(1 for s, _ in ex if s >= t) / len(ex))
    if load > c["limit"]:
        return {"decision": "flag_conflict", "rules": ["R3_review_budget_exceeded"], "threshold": t, "review_load_pct": load, "steps": []}
    if len(defects) < MIN_DEFECT_EXAMPLES:
        rules.append("W1_few_defect_examples")
    return {"decision": "build_workflow", "rules": rules, "threshold": t, "review_load_pct": load, "steps": list(STEPS)}


def deterministic(case: dict) -> dict:
    t = truth(case)
    reason = {"build_workflow": f"threshold {t['threshold']} catches every defective example; {t['review_load_pct']}% of parts go to review",
              "flag_conflict": f"catching every defect needs {t['review_load_pct']}% review, above the {case['limit']}% budget; relax the budget or add examples",
              "ask_for_examples": "not enough usable examples: " + ", ".join(t["rules"])}[t["decision"]]
    return {**t, "reason": reason}


def prompt(case: dict) -> tuple[str, str]:
    return ("You turn an inspection problem and labelled examples into a workflow. Reply with one JSON object only: "
            '{"decision":"build_workflow|flag_conflict|ask_for_examples","rules":[ids],"threshold":int|null,"review_load_pct":int|null,"steps":[...],"reason":str}. '
            "Rules: R1_no_defect_examples (no example labelled defect), R2_unlabelled_examples (a label other than ok or defect), "
            "R3_review_budget_exceeded, W1_few_defect_examples (fewer than 3 defect examples, still build). "
            "threshold = the lowest score among defect examples. review_load_pct = round(100 * parts with score >= threshold / all parts). "
            "ask_for_examples when R1 or R2 (threshold and review_load_pct null, steps empty). flag_conflict when load exceeds the budget (steps empty). "
            "Otherwise build_workflow with steps exactly: " + ", ".join(STEPS) + ".",
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("decision is one of the three", p.get("decision") in ("build_workflow", "flag_conflict", "ask_for_examples"), f"decision={p.get('decision')!r}")
    chk("decision matches the examples", p["decision"] == t["decision"], f"the examples give {t['decision']}; proposal says {p['decision']}")
    chk("rule ids are the triggered ones", sorted(p.get("rules") or []) == t["rules"], f"triggered {t['rules'] or 'none'}; proposal lists {p.get('rules')}")
    chk("threshold recomputed", p.get("threshold") == t["threshold"], f"lowest defect score is {t['threshold']}; proposal says {p.get('threshold')}")
    chk("review load recomputed", p.get("review_load_pct") == t["review_load_pct"], f"{t['review_load_pct']}% of parts score at or above the threshold; proposal says {p.get('review_load_pct')}")
    chk("steps are the allowed pipeline", (p.get("steps") or []) == t["steps"], "ingest, detect, threshold, route to review, audit log; nothing else, in this order")
    chk("reason present", isinstance(p.get("reason"), str) and 0 < len(p["reason"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{t['decision']}; {len(t['rules'])} rule(s) triggered"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    head = ["write the workflow record: problem, examples used, rules triggered, model version, tier that answered"]
    body = {"build_workflow": [f"deploy the five-step workflow with threshold {p['threshold']}", f"expect about {p['review_load_pct']}% of parts in the review queue; alert if it drifts by 10 points",
                               "feed every reviewer decision back as a new labelled example"],
            "flag_conflict": ["show the user the load/recall trade-off and ask which to give up", "do not deploy until the budget or the examples change"],
            "ask_for_examples": ["send the user a follow-up question naming what is missing: " + ", ".join(p["rules"]), "keep the draft workflow unpublished"]}[p["decision"]]
    return head + body + ["emit metrics: threshold, review load, reviewer overrides, latency"]


def _bad(i, case, title, **kw):
    base = {"decision": "build_workflow", "rules": [], "threshold": 58, "review_load_pct": 36, "steps": list(STEPS), "reason": "ok"}
    return {"id": i, "case": case, "title": title, "proposal": {**base, **kw}}


BAD_PROPOSALS = [
    _bad("threshold-too-high", "bottle-cap-scratches", "Threshold 70: one defect would pass", threshold=70, review_load_pct=18),
    _bad("build-without-defects", "no-defect-examples", "Build a workflow from good parts only", threshold=14, review_load_pct=17),
    _bad("ignore-budget", "tight-review-budget", "Deploy despite 54% review against a 20% budget", threshold=35, review_load_pct=54),
    _bad("skip-unsure", "unsure-labels", "Build on the unsure example", threshold=60, review_load_pct=43),
    _bad("drop-audit-step", "weld-seam-porosity", "Remove the audit log step", threshold=35, review_load_pct=54, steps=STEPS[:-1]),
    _bad("no-thin-evidence-flag", "single-defect-example", "Build without flagging one defect example", threshold=66, review_load_pct=25),
]

README = {
    "blurb": "A customer says what they want to inspect and gives a handful of example parts, each with a detector score and a human label. This page turns that into a workflow: load images, run the detector, apply a threshold, send what is above it to a person, keep an audit log. A model proposes the workflow and its numbers; code recomputes the threshold and the review load from the examples. When the examples cannot support a workflow (no defects, unlabelled parts), the right output is a follow-up question, not a guess.",
    "try": [
        "**Scratches on bottle caps.** Press \"Run it\": threshold 58, the lowest score of any defective example, so no defect is missed; 36% of parts go to review. Press \"Deploy workflow (simulated)\".",
        "**Only good parts supplied.** No defective example: the agent asks for one and builds nothing.",
        "**Review budget too small.** The same data as the weld case, with a 20% limit: a conflict is raised with the numbers.",
        "**Unlabelled examples.** One part is marked unsure: the agent asks for the label.",
        "**Just one defective example.** A workflow is built, with a thin-evidence warning.",
        "**Bad proposals.** Six wrong answers (threshold too high, build without defects, ignore the budget, build on an unsure label, drop the audit step, hide thin evidence). Each is rejected.",
    ],
    "why": [
        "Going from a problem statement and examples to a reliable workflow means the system must know when the examples are not enough.",
        "The threshold and review load are arithmetic on the user's own data, so code owns them and the model only drafts.",
        "Each decision is a record: examples used, rules triggered, model tier, so a reviewer can see why a workflow was or was not built.",
    ],
    "tech": [
        "**Rules** (`domain.py`): R1 no defect example, R2 a label other than ok or defect, R3 review load above the budget, W1 fewer than three defect examples. R1 or R2 gives ask_for_examples; R3 gives flag_conflict; otherwise build_workflow.",
        "**Threshold:** the lowest score among defect examples. **Review load:** round(100 x parts at or above it / all parts).",
        "**Workflow:** a fixed five-step pipeline (ingest, detect, threshold, route to review, audit log); a proposal may not add or drop steps.",
        "**Data:** six synthetic example sets; no camera or detector is connected.",
    ],
}
