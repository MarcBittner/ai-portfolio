"""Ask flow: question -> checked plan -> SQL result -> one sentence. The model may propose and phrase;
code validates the plan and verifies every number it is allowed to say."""

import json
import re

from btlake import engine, gateway, planner
from btlake.store import Lake

PLAN_SYSTEM = (
    "Turn the question into ONE JSON plan. JSON only, no prose. Keys: op (close|return|rank|universe), "
    "security (exactly as written in the question), date, start, end (YYYY-MM-DD, year 2024), known_asof "
    "(YYYY-MM-DD, or null; set it whenever the question says what was known or knew on or by a date), "
    "lookback (integer days, rank only).\n"
    'Example question: What was XYZ close on 2024-05-02 as we knew it on 2024-05-09?\n'
    'Example plan: {"op":"close","security":"XYZ","date":"2024-05-02","known_asof":"2024-05-09"}')
NARRATE_SYSTEM = ("State the result in one short sentence, using only the numbers and names in FACTS. "
                  "Do not add advice.")
NUM = re.compile(r"\d+(?:\.\d+)?")


def _numbers_ok(text: str, facts: str) -> bool:
    return set(NUM.findall(text)) <= set(NUM.findall(facts))


def _plan(q: str, lake: Lake, provider: str, visitor: str) -> tuple[dict | None, dict]:
    info = {"source": "rules", "note": "", "tier": "offline", "label": "Built-in rule planner."}
    rule, why = planner.validate(planner.rule_plan(q, lake), q, lake)
    if provider != "gateway":
        return rule, {**info, "note": why}
    r = gateway.chat(PLAN_SYSTEM, f"Question: {q}\nPlan:", 110, visitor)
    if not r or not r["text"]:
        return rule, {**info, "note": (r or {}).get("label") or "Gateway unreachable; rule planner used.",
                      "tier": (r or {}).get("tier", "offline")}
    info.update(tier=r["tier"], label=r["label"])
    model, err = planner.validate(gateway.parse_json(r["text"]), q, lake)
    if model:
        agree = rule == model
        return model, {**info, "source": "model",
                       "note": "model plan accepted" + ("" if agree else "; it differs from the rule plan")}
    return rule, {**info, "source": "rules", "note": f"model plan rejected ({err}); rule plan used"}


def ask(q: str, lake: Lake, role: str, provider: str, visitor: str = "") -> dict:
    plan, info = _plan(q, lake, provider, visitor)
    if plan is None:
        return {"status": "abstained", "plan": None, "planner": info, "table": {"columns": [], "rows": []},
                "versions": [], "lineage": [], "cutoff": "",
                "answer": {"text": "I could not turn that into a checked query: " + info["note"] +
                           ". Nothing was guessed.", "source": "rules"},
                "digest": ""}
    res = engine.run(plan, lake, role)
    res["planner"] = info
    res["answer"] = {"text": res["headline"], "source": "rules"}
    if provider == "gateway" and res["status"] == "ok":
        facts = json.dumps({"headline": res["headline"], "rows": res["table"]["rows"]}, default=str)
        r = gateway.chat(NARRATE_SYSTEM, f"Question: {q}\nFACTS: {facts}", 70, visitor)
        if r and r["text"].strip():
            txt = r["text"].strip().splitlines()[0]
            if len(txt.split()) < 4:
                res["answer"]["note"] = "model sentence too short to be useful; checked text shown"
            elif _numbers_ok(txt, facts):
                res["answer"] = {"text": txt, "source": "model", "tier": r["tier"], "label": r["label"]}
            else:
                res["answer"]["note"] = "model sentence used a number that is not in the result; checked text shown"
    return res
