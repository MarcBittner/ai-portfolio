"""Turn an emailed purchase order into priced lines.

Code reads quantities and sizes and decides what is certain. The model is only asked to choose
among candidates for a line the code could not settle, and a person confirms the choice.
"""

import re

from . import llm
from .catalog import BY_SKU, CATALOG, Item

LINE = re.compile(r"^\s*(?:[-*•]\s*)?(?:qty\s*)?\(?(\d{1,5})\)?\s*(?:x\b|ea\b|pcs?\b)?\s+(.{3,})$",
                  re.I)
PO = re.compile(r"\bPO\s*(?:#|number|no\.?)?\s*[:#]?\s*([A-Z0-9][A-Z0-9-]{2,})", re.I)

SIZE_PATTERNS = (
    (re.compile(r"\b(\d+(?:\.\d+)?)\s*-?\s*ton\b"), "{}ton"),
    (re.compile(r"\b(\d+)\s*(?:ft|feet|foot|')(?![a-z])"), "{}ft"),
    (re.compile(r"\b(\d+)\s*(?:a|amp)\b"), "{}a"),
    (re.compile(r"\b(\d+)\s*(?:v|volt)\b"), "{}v"),
    (re.compile(r"\b(1-1/4|\d{1,2}/\d{1,2})(?![\d/])"), "{}"),
)


def sizes_in(text: str) -> set[str]:
    found: set[str] = set()
    rest = text.lower()
    for pattern, fmt in SIZE_PATTERNS:
        for m in pattern.finditer(rest):
            found.add(fmt.format(m.group(1)))
        rest = pattern.sub(" ", rest)
    return found


def words_in(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9-]+", text.lower()))


def score(item: Item, words: set[str], sizes: set[str]) -> float:
    hits = len(words & set(item.words))
    if not hits:
        return 0.0
    # "10 ft" is a length most items are sold in, so only sizes the item declares can conflict.
    kinds = {_kind(s) for s in item.sizes}
    for s in sizes:
        if _kind(s) in kinds and s not in item.sizes:
            return 0.0
    return hits + 2.0 * len(sizes & set(item.sizes))


def _kind(size: str) -> str:
    for suffix in ("ton", "ft", "sq", "1p", "a", "v"):
        if size.endswith(suffix):
            return suffix
    return "dim"


def match(description: str) -> tuple[str, list[Item]]:
    words, sizes = words_in(description), sizes_in(description)
    ranked = sorted(((score(i, words, sizes), i) for i in CATALOG), key=lambda p: -p[0])
    ranked = [p for p in ranked if p[0] > 0]
    if not ranked:
        return "no_match", []
    best = ranked[0][0]
    top = [i for s, i in ranked if s == best]
    if len(top) == 1 and (len(ranked) == 1 or best - ranked[1][0] >= 1):
        return "matched", top
    return "review", [i for s, i in ranked if s >= best - 1][:4]


def ask_model(description: str, notes: str, options: list[Item], visitor: str = "") -> dict:
    listing = "\n".join(f"{n}. {i.name}" for n, i in enumerate(options, 1))
    try:
        reply = llm.chat(
            "You match a contractor's order line to a catalog. Use the email for hints. "
            "Reply with the option number only, or 0 if the email does not say.",
            f"Email: {notes[:300]}\nOrdered item: {description}\nOptions:\n{listing}\n"
            "Which option number?",
            max_tokens=4,
            visitor=visitor,
        )
    except llm.Unavailable as e:
        return {"sku": None, "source": f"model unavailable ({e}); left for a person"}
    m = re.search(r"\d+", reply.text)
    n = int(m.group()) if m else 0
    if not 1 <= n <= len(options):
        return {"sku": None, "source": f"{reply.source}: no usable choice; left for a person"}
    return {"sku": options[n - 1].sku, "source": reply.source}


def read_order(text: str, use_model: bool = True, visitor: str = "", max_model_calls: int = 3):
    po = PO.search(text)
    notes = " ".join(ln.strip() for ln in text.splitlines() if not LINE.match(ln))
    lines, calls, total = [], 0, 0
    for raw in text.splitlines():
        m = LINE.match(raw)
        if not m:
            continue
        qty, desc = int(m.group(1)), m.group(2).strip()
        status, options = match(desc)
        line = {"qty": qty, "text": desc, "status": status, "sku": None, "name": None,
                "amount_cents": None, "suggestion": None,
                "candidates": [{"sku": i.sku, "name": i.name} for i in options]}
        if status == "matched":
            item = options[0]
            line |= {"sku": item.sku, "name": item.name, "amount_cents": qty * item.price_cents}
            total += line["amount_cents"]
        elif status == "review" and use_model and calls < max_model_calls:
            calls += 1
            s = ask_model(desc, notes, options, visitor)
            if s["sku"]:
                s["name"] = BY_SKU[s["sku"]].name
            line["suggestion"] = s
        lines.append(line)
    waiting = sum(ln["status"] != "matched" for ln in lines)
    return {
        "po": po.group(1).upper() if po else None,
        "lines": lines,
        "total_cents": total,
        "waiting_for_person": waiting,
        "can_post": bool(lines) and not waiting and po is not None,
    }


SAMPLES = {
    "Electrical reorder": """Hi, please put this on account for Thursday. PO #E-10482
10 x romex 12/2 250 ft
40 EMT conduit 1/2
6 breaker 20 amp GFCI
Thanks, Dana""",
    "Plumbing, one vague line": """PO 77-PL-3091
Rough-in for the Maple St job. The PEX is for the hot water lines, so red please.
12 copper pipe 3/4
60 copper 90 elbow 1/2
3 pex tubing 1/2 100 ft
2 ball valve 3/4""",
    "HVAC and roofing": """PO: RH-5520
2 condensing unit 3 ton
2 line set 3/8 x 3/4 25 ft
30 bundle architectural shingles charcoal
4 synthetic underlayment roll
1 skylight flashing kit""",
}
