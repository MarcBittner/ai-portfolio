"""Plain-language change notice for non-engineers. Code supplies the facts and checks the text."""
import re

SYSTEM = ("You explain an IT configuration change to non-engineers. Use only the facts given. Three short sentences: "
          "what changes, the risk, how to undo it. Do not invent names, numbers or systems.")


def facts(pr: dict, result: dict) -> dict:
    labels = "; ".join(result["plan"])
    failed = "; ".join(c["detail"] for c in result["checks"] if not c["ok"]) or "no check failed"
    text = (f"Change: {pr['title']}. Settings: {labels}. Pipeline decision: {result['verdict']}. "
            f"Risk: {failed}. Undo: {pr.get('rollback') or 'not written'}")
    return {"text": text, "verdict": result["verdict"]}


def verify(text: str, f: dict) -> tuple[bool, str]:
    allowed = set(re.findall(r"\d+", f["text"]))
    extra = [n for n in re.findall(r"\d+", text) if n not in allowed]
    if extra:
        return False, f"states number(s) {extra} that are not in the facts"
    low = text.lower()
    if f["verdict"] == "block" and re.search(r"\b(safe to (merge|apply)|has been (approved|applied|merged)|no risk)\b", low):
        return False, "says a blocked change is safe or already applied"
    if not re.search(r"undo|revert|roll|restore|not written", low):
        return False, "does not say how to undo the change"
    return True, "numbers match the facts and the way to undo it is stated"
