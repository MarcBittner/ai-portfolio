"""The model words the finding; code checks every action and cause it names against the computed report."""

import re

from replaycheck import llm

CAUSES = {"clock", "build_dir", "listing", "toolchain", "stale_cache", "torn_write"}
SYSTEM = ("You are a build engineer. Explain in at most 4 short sentences why this build replay failed and "
          "what to change. Name only the actions and causes given. Do not invent numbers.")


def template(report: dict) -> str:
    bad = [x for x in report["steps"] if x["cause"]]
    if not bad:
        return "Every action replayed to the recorded digest from the pinned inputs on the fresh worker."
    return " ".join(f"{x['action']}: {x['why']}. Fix: {x['fix']}." for x in bad)


def check(text: str, report: dict) -> str | None:
    actions = {x["action"] for x in report["steps"]}
    named = set(re.findall(r"\b[\w]+\.(?:o|cert)\b|\bprover\b", text))
    unknown = named - actions
    if unknown:
        return f"names an action that was not in the build: {sorted(unknown)[0]}"
    for cause in CAUSES - set(report["causes"]):
        if cause in text:
            return f"names a cause the checker did not find: {cause}"
    return None


def explain(report: dict, use_model: bool, simulate_bad: bool, visitor: str = "") -> dict:
    base = {"template": template(report)}
    if not use_model:
        return {**base, "text": base["template"], "source": "template", "note": "model not requested"}
    bad = [x for x in report["steps"] if x["cause"]]
    prompt = "Findings:\n" + "\n".join(f"- {x['action']}: cause {x['cause']}; {x['why']}" for x in bad) \
        if bad else "No findings: every action replayed identically."
    if simulate_bad:
        got = {"text": "libfoo.o was rebuilt with a wrong cache key.", "tier": "simulated",
               "label": "simulated wrong answer"}
    else:
        got = llm.chat(SYSTEM, prompt, visitor)
    if not got:
        return {**base, "text": base["template"], "source": "template", "note": f"model unavailable ({llm.last_error})"}
    problem = check(got["text"], report)
    if problem:
        return {**base, "text": base["template"], "source": "template", "rejected": got["text"],
                "note": f"model answer rejected: {problem}", "tier": got["tier"]}
    return {**base, "text": got["text"], "source": "model", "tier": got["tier"], "label": got["label"],
            "note": "every action and cause the answer names was checked against the report"}
