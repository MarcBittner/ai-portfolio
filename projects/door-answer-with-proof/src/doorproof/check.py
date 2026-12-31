"""Code's say over a model's answer: a statement stays only with its proof.

A proof is a source that was given, a box, and the words read there. It holds when a thing drawn in that
place (overlap of at least half, the threshold of the method this follows) says those words. The check
proves that the place exists and says that. It does not prove the reasoning from it.
"""
import re

from doorproof.prompt import ELEMENTS, SOURCES

ENOUGH_OVERLAP = 0.5
UNITS = {"MM", "MIN", "MINS", "MINUTE", "MINUTES"}


def iou(a: list, b: list) -> float:
    """Area two boxes share over the area they cover together."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    shared = max(w, 0) * max(h, 0)
    covered = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - shared
    return shared / covered if covered > 0 else 0.0


def words(text: str) -> list[str]:
    return re.findall(r"[A-Z]+|\d+", text.upper())


def says(element: dict, read: str) -> bool:
    wanted, there = words(read), words(element["text"])
    if element["kind"] == "symbol":
        return wanted == there
    return bool(wanted) and any(there[i:i + len(wanted)] == wanted for i in range(len(there)))


def usable_box(box) -> bool:
    return (isinstance(box, list) and len(box) == 4
            and all(isinstance(v, int | float) and not isinstance(v, bool) for v in box)
            and box[0] < box[2] and box[1] < box[3])


def fit(source: str, box: list, read: str) -> float:
    """The best overlap of this box with a thing on this source that says these words."""
    return max((iou(box, e["box"]) for e in ELEMENTS[source]["elements"] if says(e, read)), default=0.0)


def check_proof(raw, evidence: list[str]) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    source, box, read = raw.get("source"), raw.get("box"), raw.get("read")
    read = read[:200] if isinstance(read, str) else ""
    proof = {"source": source if source in SOURCES else None, "box": None, "read": read, "ok": False, "iou": 0.0}
    if source not in evidence:
        proof["reason"] = "it points to a sheet or picture that was not given"
    elif not usable_box(box) or not read:
        proof["reason"] = "it gives no usable box or no words"
    else:
        proof["box"] = box
        proof["iou"] = round(fit(source, box, read), 3)
        proof["ok"] = proof["iou"] >= ENOUGH_OVERLAP
        if not proof["ok"]:
            proof["reason"] = f"the boxed place does not say “{read}”"
    return proof


def numbers(text: str) -> list[tuple[str, bool]]:
    """Each number in a sentence, and whether it is a quantity (a unit follows it)."""
    found = words(text)
    return [(w, i + 1 < len(found) and found[i + 1] in UNITS) for i, w in enumerate(found) if w.isdigit()]


def check(reply, question: str, evidence: list[str]) -> dict:
    reply = reply if isinstance(reply, dict) else {}
    raw = reply.get("statements")
    statements = []
    for item in (raw if isinstance(raw, list) else [])[:4]:
        item = item if isinstance(item, dict) else {}
        proofs = item.get("proofs")
        statements.append({"text": str(item.get("text", ""))[:400],
                           "proofs": [check_proof(p, evidence) for p in (proofs if isinstance(proofs, list) else [])][:8]})

    # Names such as a door mark or room number may come from any proved place; quantities may not.
    names = set(words(question)) | {w for s in SOURCES.values() for w in words(s["title"])}
    names |= {w for s in statements for p in s["proofs"] if p["ok"] for w in words(p["read"])}

    for s in statements:
        bad = next((p for p in s["proofs"] if not p["ok"]), None)
        own = {w for p in s["proofs"] if p["ok"] for w in words(p["read"])}
        found = sorted(numbers(s["text"]), key=lambda pair: not pair[1])
        unproved = [n for n, quantity in found if n not in (own if quantity else own | names)]
        if not s["proofs"]:
            s["reason"] = "it came with no proof"
        elif bad:
            s["reason"] = bad["reason"]
        elif unproved:
            mark = re.search(rf"\bD{unproved[0]}\b", s["text"])
            s["reason"] = f"its boxes do not show {mark.group() if mark else 'the number ' + unproved[0]}"
        elif not s["text"]:
            s["reason"] = "it says nothing"
        s["ok"] = "reason" not in s

    struck = sum(not s["ok"] for s in statements)
    verdict = reply.get("verdict")
    missing = str(reply.get("missing") or "")[:300]
    if verdict not in ("yes", "no"):
        verdict = "cannot_tell"
    elif struck or not statements:
        verdict, missing = "cannot_tell", "A proof for every sentence of the model's answer. See the struck one below."
    elif missing:
        missing = ""
    return {"verdict": verdict, "statements": statements, "struck": struck,
            "missing": missing or ("The model did not say what is missing." if verdict == "cannot_tell" else "")}
