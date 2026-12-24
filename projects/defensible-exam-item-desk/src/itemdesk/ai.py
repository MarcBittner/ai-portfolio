"""A model behind an OpenAI-compatible address may draft the repair. The checks that found the fault decide whether it is shown."""
import json
import os
import re
import threading

import httpx

from .items import LETTERS, Item, brief, check, fits, repair, significant

SYSTEM = ("You edit multiple-choice exam items. Repair only the faults listed. Keep the topic, the tested knowledge, every number in the stem "
          "and the right answer. Four options of similar length, one right. No 'all of the above'. Plain English. "
          'Reply with JSON only: {"stem": "...", "options": ["...", "...", "...", "..."], "key": "A"}')
slots = threading.BoundedSemaphore(4)


def gateway(system: str, prompt: str) -> tuple[str, str]:
    head = {"user-agent": "defensible-exam-item-desk"}
    if os.environ.get("LLM_API_KEY"):
        head["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 600, "temperature": 0.2}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", json=body, headers=head, timeout=httpx.Timeout(25, connect=4))
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise ValueError("no model")
    return d["choices"][0]["message"]["content"], str(d.get("x_label") or d.get("model") or "language model")[:60]


def read_draft(old: Item, text: str) -> Item:
    data = json.loads(text[text.index("{"): text.rindex("}") + 1])
    options = [re.sub(r"^\s*[A-D][).]\s+", "", str(o)).strip() for o in data["options"]]
    key = str(data["key"]).strip(" .)").upper()
    if len(options) != 4 or not all(options) or key not in LETTERS or len(key) != 1:
        raise ValueError("needs four options and a key")
    stem = " ".join(str(data["stem"]).split())
    if not stem or any("\n" in o for o in options):
        raise ValueError("needs one stem")
    return Item(old.id, old.domain, old.level, stem, tuple(options), key, old.ref, old.read)


def objection(old: Item, new: Item, terms: list) -> str:
    """Why a draft is not shown, or nothing."""
    before, after = check(old, terms), check(new, terms)
    faults = [f for f in after.findings if f.fix != "note"]
    if faults:
        return f"the draft still has a fault: {faults[0].text}"
    if sorted(re.findall(r"\d[\d,.]*\d|\d", old.stem)) != sorted(n for n in re.findall(r"\d[\d,.]*\d|\d", new.stem) if n != "1.5" or "1.5" in old.stem):
        return "the draft changed the numbers in the stem"
    if before.worked and before.worked.right and not before.worked.unused:
        if not after.worked or not after.worked.right or after.worked.kind != before.worked.kind:
            return "the draft asks for a different calculation"
        meant = [r for r in before.worked.right if fits(old.answer, r.value, before.worked.unit)]
        if meant and not any(fits(new.answer, r.value, before.worked.unit) for r in meant):
            return "the draft changed the right answer"
    if not before.worked:
        a, b = significant(old.answer), significant(new.answer)
        if a and len(a & b) < len(a) / 3:
            return "the draft changed what the right answer says"
        if len(significant(old.stem) & significant(new.stem)) < len(significant(old.stem)) / 3:
            return "the draft asks a different question"
    if new.stem == old.stem and new.options == old.options and new.key == old.key:
        return "the draft changed nothing"
    return ""


def draft(item: Item, terms: list, ask_model: bool = True, chat=gateway) -> dict:
    report = check(item, terms)
    why = "No model is connected"
    if ask_model and (chat is not gateway or os.environ.get("LLM_GATEWAY_URL")):
        if slots.acquire(timeout=2):
            try:
                text, label = chat(SYSTEM, f"Item:\n{item.text()}\n\nFaults:\n{brief(report)}")
                new = read_draft(item, text)
                why = objection(item, new, terms)
                if not why:
                    return {"item": new, "by": "model", "label": label, "did": ["Rewritten by the model. It passed the same checks as any other item"], "why": ""}
                why = f"A model answered, and its draft was turned down: {why}"
            except (httpx.HTTPError, httpx.InvalidURL, AttributeError, KeyError, IndexError, TypeError, ValueError):
                why = "The model gave no usable answer"
            finally:
                slots.release()
        else:
            why = "The model is busy"
    new, did = repair(item, terms)
    return {"item": new, "by": "rules", "label": "", "did": did, "why": why}
