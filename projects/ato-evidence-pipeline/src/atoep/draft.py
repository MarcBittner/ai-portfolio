import re

from atoep.engine import ssp_statement

SYSTEM = ("Rewrite the control facts as a System Security Plan implementation statement in exactly two short sentences. "
          "Name the control id. State the status given. If anything fails, say what fails. Use only the facts given. "
          "Never use the words all, every, fully, always, compliant or authorized.")
BANNED = ("all", "every", "fully", "always", "compliant", "authorized", "authorised")


def prompt(ctl: dict) -> tuple[str, str]:
    return SYSTEM, f"Facts: {ssp_statement(ctl)}\nStatement:"


def verify(ctl: dict, text: str) -> str | None:
    """None when the draft is acceptable, else the reason it was rejected."""
    low = text.lower()
    if ctl["control"].lower() not in low:
        return "does not name the control"
    if ctl["status"] not in low:
        return "does not state the status"
    words = set(re.findall(r"[a-z]+", low))
    if words & set(BANNED):
        return "overstates"
    facts = ssp_statement(ctl)
    if set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", facts)):
        return "uses a figure that is not in the facts"
    for f in ctl["failing"]:
        if f.split(" ", 1)[1].lower() not in low:
            return "drops a failing resource"
    return None
