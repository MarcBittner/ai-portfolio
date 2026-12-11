"""Why a case was flagged. Code writes a correct explanation; a model may rephrase it and code checks the result."""

import re

NEXT = {
    "bulk": "Suspend the export token now and confirm with the person that the export was theirs.",
    "scopes": "Narrow the service token to the sections it declares and rotate it.",
    "relationship": "Ask the person for the case reason; if there is none, send it to the privacy officer.",
}


def code_explain(a: dict) -> str:
    facts = "; ".join(s["evidence"] for s in a["signals"])
    return f"{a['title']}. Flagged because: {facts}. Next step: {NEXT[a['fix']]}"


def build_prompt(a: dict) -> tuple[str, str]:
    facts = "\n".join(f"- {s['evidence']}" for s in a["signals"])
    return ("You explain a patient-record access alert to a lab operations manager. Write two short plain sentences: "
            "what happened and why it is unusual. Use the staff member's name. Use only the facts given. "
            "Do not guess motives and do not add numbers.",
            f"{a['title']}\n{facts}")


def verify(text: str, a: dict) -> tuple[bool, str]:
    source = " ".join(build_prompt(a)[1].split())
    stray = set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", source))
    if stray:
        return False, f"rejected: states numbers that are not in the evidence ({', '.join(sorted(stray))})"
    if not any(w.lower() in text.lower() for w in a["staff_name"].split()):
        return False, "rejected: does not say who the alert is about"
    if re.search(r"\b(stole|steal\w*|guilty|criminal|malicious\w*|snoop\w*|spy\w*|stalk\w*|curiosity|personal gain)\b", text, re.I):
        return False, "rejected: guesses at motive, which the log cannot show"
    if re.search(r"\b(not (a |an )?(concern|unusual|problem)|no (concern|issue)|is (legitimate|authori[sz]ed|appropriate))\b", text, re.I):
        return False, "rejected: tries to clear the alert, which only a person may do"
    if len(text) > 600:
        return False, "rejected: too long"
    return True, "accepted: names the person, adds no numbers and guesses no motive"
