"""A model phrases an answer from the retrieved lines only; a sentence the cited lines do not carry is held back."""
import re

from refpack import data, retrieve

SYSTEM = ("Answer the question in one short sentence using only the numbered lines. "
          "Copy drug names and numbers exactly. End with the line ids you used in square brackets.")
COMMON = set(("the a an is are was were of on in at to for and or with patient patients their his her they has have had "
              "be been now current currently latest most recent does do not no who which this that it its from by as "
              "due should per line lines").split())


def unsupported(sentence: str, cited: list[str], question: str) -> list[str]:
    """Words and numbers of the sentence found in neither the cited lines nor the question."""
    have = set(retrieve.words(" ".join(cited) + " " + question))
    said = retrieve.words(re.sub(r"\[[^\]]*\]", " ", sentence))
    stems = {w[:5] for w in have}
    return sorted({w for w in said if w not in COMMON and w not in have and (w.isdigit() or w[:5] not in stems)})


def draft(packet: str, field: str, result: dict, extra: str, visitor: str, chat) -> dict:
    hits = [s for s in result["spans"] if s["step"] == "retrieve"][-1]["hits"]
    question = data.QUESTIONS[field]
    prompt = "\n".join(f"[{h['id']}] ({h['date']}) {h['text']}" for h in hits) + f"\n\nQuestion: {question}"
    try:
        g = chat(SYSTEM, prompt, visitor, max_tokens=80)
    except RuntimeError as e:
        return {"used": False, "note": f"Model not used: {e}. The rule answer stands."}
    if g["tier"] == "offline":
        return {"used": False, "note": "No model is reachable right now. The rule answer stands."}
    ids = set(re.findall(r"(?:p|yours\.)\d+(?:\.\d+)?", " ".join(re.findall(r"\[([^\]]*)\]", g["text"]))))
    cited = [f"{h['date']} {h['text']}" for h in hits if h["id"] in ids]
    bad = unsupported(g["text"], cited, question) if cited else []
    held = "it cites no retrieved line" if not cited else f"not in the cited lines: {', '.join(bad)}" if bad else ""
    return {"used": True, "text": g["text"].strip(), "held": held, "model": g["label"] or g["model"] or g["tier"], "ms": g["ms"]}
