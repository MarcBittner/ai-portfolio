"""The customer readout. Code writes every result and figure; a model only words the proposed next step."""
import json
import os
import re
import urllib.request

from .case import Terms, assess, money

SYSTEM = ("You are a vendor writing to a rail operator's maintenance director after a predictive maintenance pilot. "
          "Write 2 plain sentences proposing the next step for the decision given and why it helps the maintenance "
          "crews. The results are reported separately, so state no results and no numbers. No greeting, no markdown.")
PRODUCTION_STEP = ("We propose a production contract for the fleet, starting with a named owner on your side for "
                   "each alert and a review of every false alarm with your crews.")
EXTEND_STEP = ("We propose to extend the pilot on the same motors, work through what was missed with your crews and "
               "score it again against the same exit criteria before any contract.")
REPRICE_STEP = ("We will bring back a revised price before proposing a production contract, so that the value to your "
                "maintenance budget is clear.")
# decision: (words a matching step has to use, template)
NEXT_STEPS = {
    "Propose the production contract": ("contract|production|rollout|roll out|fleet", PRODUCTION_STEP),
    "Extend the pilot": ("extend|continue|longer|further", EXTEND_STEP),
    "Reprice before proposing": ("price|pricing|terms", REPRICE_STEP),
}
# A sentence with no results in it has no use for numbers, totals or verdicts on the criteria.
BANNED = re.compile(r"\d|%|\$|\b(one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|million|half|"
                    r"double|twice|all|every|always|never|none|zero|guarantee\w*|eliminat\w*|criteri\w*|met|passed|"
                    r"exceeded|accura\w*|success\w*|proved|proven)\b", re.IGNORECASE)


def facts(case: dict) -> str:
    missed = [c["name"] for c in case["criteria"] if not c["met"]]
    return "\n".join([f"Decision: {case['verdict']}.",
                      "Pilot subject: bearing fault alerts on traction motors.",
                      f"Fell short on: {'; '.join(missed).lower() if missed else 'nothing'}."])


def results_sentences(case: dict) -> str:
    r = case["results"]
    d = r["detector"]
    false = len(d["false_alarms"])
    missed = [c["name"].lower() for c in case["criteria"] if not c["met"]]
    met = len(case["criteria"]) - len(missed)
    return (f"Over {r['weeks']} weeks on {len(r['motors'])} traction motors the detector flagged {len(d['caught'])} of "
            f"{d['defects']} bearing defects a median of {d['lead_weeks']:g} weeks before the motor was pulled, and "
            f"flagged {false} healthy {'motor' if false == 1 else 'motors'}. {met} of {len(case['criteria'])} exit "
            f"criteria are met{'; missed: ' + '; '.join(missed) if missed else ''}. With a sample this small the true "
            f"catch rate could be anywhere from {d['interval'][0]}% to {d['interval'][1]}%.")


def money_sentence(case: dict, terms: Terms) -> str:
    m = case["money"]
    return (f"For a fleet of {terms.fleet:,} motors, a year of avoided failures is worth {money(m['avoided'])}, "
            f"wasted inspections cost {money(m['wasted'])} and the subscription is {money(m['fee'])}, "
            f"which leaves the operator {money(m['net'])}.")


def problem(text: str, verdict: str) -> str:
    if not 60 <= len(text) <= 500:
        return "Model reply was empty or too long"
    if BANNED.search(text):
        return "Model stated a result or a number, which is left to code"
    if not re.search(NEXT_STEPS[verdict][0], text, re.IGNORECASE):
        return "Model proposed a step that does not match the decision"
    if verdict != "Propose the production contract" and re.search(r"\b(sign|proceed to production|roll ?out)\b", text,
                                                                  re.IGNORECASE):
        return "Model proposed going to production against the decision"
    return ""


def tidy(text: str) -> str:
    text = " ".join(text.split())
    return re.sub(r"^(decision:[^.]*\.|proposal:|next step:)\s*", "", text, flags=re.IGNORECASE)


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "pilot-to-contract"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def readout(terms: Terms, visitor: str = "", chat=gateway) -> dict:
    case = assess(terms)
    given = facts(case)
    step, written_by, reason = NEXT_STEPS[case["verdict"]][1], "Template (no model)", "No model configured"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, given, visitor)
            text = tidy(text)
            reason = problem(text, case["verdict"])
            if not reason:
                step, written_by = text, label
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"results": f"{results_sentences(case)} {money_sentence(case, terms)}", "next_step": step,
            "written_by": written_by, "facts": given,
            "check": f"{reason}. Template next step shown" if reason else
            "Kept: no numbers or result claims, and the step matches the decision"}
