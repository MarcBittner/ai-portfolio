"""Checks on what the model sends back. Anything that fails is shown as rejected, with the reason."""

import re

from automation_gate import rules

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
APPROVING = re.compile(r"\b(safe to run|safe to ship|approved|good to go|no problems?|nothing wrong)\b", re.I)


def allowed_numbers(findings: list[dict], obs: dict | None) -> set[str]:
    nums = {"1", "2", "3", "9", "8"} | {str(f["line"]) for f in findings} | {str(len(findings))}
    if obs:
        for group in (obs["sms"], obs["payments"]):
            for v in group.values():
                nums |= {str(v), f"{v:,}" if isinstance(v, int) else str(v)}
        nums |= {f"{obs['payments']['extra_cents'] / 100:,.2f}"}
    return nums


def explanation(obj, verdict: str, findings: list[dict], obs: dict | None) -> tuple[dict | None, list[str]]:
    if not isinstance(obj, dict) or not all(isinstance(obj.get(k), str) for k in ("summary", "next_step")):
        return None, ["reply was not the expected {summary, next_step} object"]
    text = obj["summary"] + " " + obj["next_step"]
    problems = []
    if len(text) > 520:
        problems.append("too long")
    ok = allowed_numbers(findings, obs)
    for n in NUM.findall(text):
        if n.rstrip(".,") not in ok:
            problems.append(f"number {n.rstrip('.,')} is not in the review or the rehearsal")
    if verdict != "SHIP" and APPROVING.search(text):
        problems.append(f"calls the script fine although the verdict is {verdict}")
    if re.search(r"https?://", text):
        problems.append("contains a link")
    return (None, problems) if problems else ({"summary": obj["summary"], "next_step": obj["next_step"]}, [])


def fix(original: dict, new_code: str) -> tuple[dict | None, list[str]]:
    problems = []
    if not rules.has_run_entrypoint(new_code):
        problems.append("does not define run(crm, sms, email, payments, dry_run=True)")
    if not rules.sdk_calls(new_code):
        problems.append("no longer calls any connector, so it does nothing")
    result = rules.check(new_code)
    if rules.RANK[result["verdict"]] >= rules.RANK[original["verdict"]]:
        problems.append(f"the review still says {result['verdict']}")
    return (None, problems) if problems else (result, [])
