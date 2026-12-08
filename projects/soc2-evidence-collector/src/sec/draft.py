import re

from sec.controls import BY_ID

SYSTEM = ("Write a ticket note for the owning team in two short sentences: what is wrong with the named resource, "
          "then the fix. Use only the facts given.")


def prompt(check_id: str, resource: str, observed: str) -> tuple[str, str]:
    c = BY_ID[check_id]
    return SYSTEM, (f"Facts: check {check_id} ({c['title']}); resource {resource}; observed {observed}; "
                    f"required {c['required']}; owner {c['owner']}; fix: {c['fix']}.\nNote:")


def template(check_id: str, resource: str, observed: str) -> str:
    c = BY_ID[check_id]
    return f"{c['owner']}: {resource} fails {check_id} ({observed}; required {c['required']}). {c['fix']}."


def verify(text: str, check_id: str, resource: str, observed: str) -> tuple[bool, str]:
    facts = prompt(check_id, resource, observed)[1]
    if resource.lower() not in text.lower():
        return False, f"does not name {resource}"
    for number in re.findall(r"\d+", text):
        if number not in facts:
            return False, f"figure {number} is not in the facts"
    if re.search(r"\b(deactivated|rotated|resolved|already|has been|have been|was)\b", text, re.I):
        return False, "may say something already happened"
    other = set(re.findall(r"\b(?:IAM|MAIL|GIT|AWS|MAC|CC)-?\d(?:\.\d)?\b", text)) - {check_id, BY_ID[check_id]["criterion"]}
    if other:
        return False, f"cites {sorted(other)[0]}, which is not in the facts"
    if len(text.split()) > 80 or "Facts:" in text:
        return False, "too long or repeats the input"
    return True, "names the resource; no other control; every figure is in the facts"
