import re

SYSTEM = ("Rewrite the task as one plain sentence for a ticket. Keep the control id in square brackets "
          "and the number of days. Output only the sentence.")
EXAMPLE = ("Task: Add the new access path to the quarterly review scope and keep the signed review. "
           "Owner: IT. Control id: C02. Days: 60.\n"
           "Sentence: IT will add the new access path to the quarterly review and file the signed review within 60 days [C02].")
LABELS = ("Task:", "Owner:", "Control id:", "Days:", "Sentence:")


def task_text(f: dict) -> str:
    return f"Task: {f['remediation']} Owner: {f['owner']}. Control id: {f['control']}. Days: {f['due_days']}."


def build_prompt(f: dict) -> tuple[str, str]:
    return SYSTEM, f"{EXAMPLE}\n\n{task_text(f)}\nSentence:"


def verify_draft(text: str, f: dict) -> tuple[bool, str]:
    """Accept only a one-sentence rewrite that keeps the control id and the deadline and adds no figure."""
    if any(label in text for label in LABELS):
        return False, "repeats the input labels instead of a sentence"
    if f"[{f['control']}]" not in text:
        return False, f"does not cite [{f['control']}]"
    if f"{f['due_days']} days" not in text:
        return False, f"does not keep the {f['due_days']}-day deadline"
    known = task_text(f)
    for num in re.findall(r"\d+", text.replace(f"[{f['control']}]", "")):
        if num not in known:
            return False, f"figure {num} is not in the finding"
    if len(text.split()) > 60:
        return False, "too long"
    return True, "keeps the control id and deadline; adds no figure"
