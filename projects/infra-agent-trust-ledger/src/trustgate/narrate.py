import re

from trustgate import gateway

SYSTEM = ("You write a two-sentence note for the engineer reviewing an agent's infrastructure change. "
          "The verdict is already decided; do not change it. Cite check ids like [C2]. No commands.")


def fallback(result: dict) -> str:
    failed = [c for c in result["checks"] if not c["ok"]]
    if failed:
        return " ".join(f"{c['detail'][0].upper()}{c['detail'][1:]} [{c['id']}]." for c in failed)
    return result["reason"]


def problem(text: str, result: dict) -> str:
    known = {c["id"] for c in result["checks"]}
    cited = set(re.findall(r"C\d+", text))
    failed = {c["id"] for c in result["checks"] if not c["ok"]}
    if not cited:
        return "cited no check"
    if cited - known:
        return "cited a check that does not exist"
    if failed and not cited & failed:
        return "did not cite a failed check"
    if failed and re.search(r"safe to (merge|apply)|all checks pass|approved", text, re.I):
        return "called a rejected change safe"
    if re.search(r"\b(kubectl|terraform apply|gcloud|rm -rf)\b", text):
        return "contained a command"
    return ""


def note(proposal, result: dict, visitor: str) -> dict:
    facts = "\n".join(f"{c['id']} {c['name']}: {'pass' if c['ok'] else 'FAIL - ' + c['detail']}" for c in result["checks"])
    prompt = f"Ticket: {proposal.ticket}\nVerdict: {result['verdict']}\nChecks:\n{facts}"
    try:
        text, tier, label = gateway.chat(SYSTEM, prompt, visitor, max_tokens=110)
    except gateway.GatewayError as e:
        return {"text": fallback(result), "source": "code", "why": f"model unavailable: {e}"}
    bad = problem(text, result)
    if bad:
        return {"text": fallback(result), "source": "code", "why": f"model note discarded: it {bad}"}
    return {"text": text.strip(), "source": f"model ({label or tier})", "why": ""}
