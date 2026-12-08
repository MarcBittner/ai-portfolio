import re

SYSTEM = ("You help a compliance program manager. Write exactly two short sentences: the first says what is missing, "
          "the second names the evidence that would close it and the owner. Use only the facts given. "
          "Mention the control id in square brackets.")


def build_prompt(f: dict) -> tuple[str, str]:
    ev = "; ".join(f"{e['id']} {e['title']} ({e['kind']}, {e['date']})" for e in f["evidence"]) or "none on file"
    return SYSTEM, (f"Control [{f['control']}]: {f['title']}. Requirement: {f['requirement']}\n"
                    f"Finding: {f['status_label']}. {f['reason']}\nEvidence on file: {ev}\n"
                    f"Owner: {f['owner']}. Priority {f['priority']}, due in {f['due_days']} days.")


def verify_draft(text: str, f: dict) -> tuple[bool, str]:
    """A draft is accepted only if it names the control and invents no figure or evidence id."""
    if f"[{f['control']}]" not in text:
        return False, f"does not cite [{f['control']}]"
    context = build_prompt(f)[1]
    for num in re.findall(r"\d+", text):
        if num not in context:
            return False, f"figure {num} is not in the finding"
    known = {e["id"] for e in f["evidence"]}
    for eid in re.findall(r"\bE\d{2}\b", text):
        if eid not in known:
            return False, f"evidence {eid} is not attached to this control"
    if len(text.split()) > 90:
        return False, "too long"
    return True, "cites the control; every figure and evidence id is in the finding"
