import re

from . import llm
from .catalog import Item
from .search import candidates, score, tokens

SYSTEM = ("You match a kitchen's wording to one wholesale catalog item. "
          "Reply with only the number of the best option, or 0 if none fits.")
LINE = re.compile(r"^\s*(?:(\d+)\s*(?:x|cases?|cs)?\s+)?(.+?)\s*$", re.I)
CLEAR_GAP = 0.15


def split_request(text: str) -> list[tuple[int, str]]:
    parts = [p for p in re.split(r"[,\n;]| and ", text, flags=re.I) if p.strip()]
    out = []
    for p in parts:
        m = LINE.match(p)
        if m and m.group(2):
            out.append((int(m.group(1) or 1), m.group(2)))
    return out


def _ask_model(phrase: str, options: list[Item], visitor: str) -> dict:
    listing = "\n".join(f"{n}. {o.name} ({o.pack})" for n, o in enumerate(options, 1))
    try:
        reply = llm.chat(SYSTEM, f"Kitchen wrote: {phrase}\nOptions:\n{listing}\nNumber:",
                         visitor=visitor)
    except llm.Unavailable as e:
        return {"sku": None, "source": f"model unavailable ({e}); pick one yourself"}
    m = re.search(r"\d+", reply.text)
    n = int(m.group()) if m else 0
    if not 1 <= n <= len(options):
        return {"sku": None, "source": f"{reply.source}: no usable choice; pick one yourself"}
    return {"sku": options[n - 1].sku, "source": reply.source}


def read_request(text: str, operator: str, use_model: bool = True, visitor: str = "",
                 max_model_calls: int = 3) -> list[dict]:
    out, calls = [], 0
    for qty, phrase in split_request(text)[:12]:
        opts = candidates(phrase, operator, 4)
        q = tokens(phrase)
        scores = [score(q, o) for o in opts]
        row = {"phrase": phrase, "qty": qty, "options": [
            {"sku": o.sku, "name": o.name, "pack": o.pack} for o in opts]}
        if not opts:
            row.update(status="not_found", sku=None, how="no catalog item resembles this")
        elif len(opts) == 1 or scores[0] - scores[1] >= CLEAR_GAP:
            row.update(status="matched", sku=opts[0].sku, how="rules: one clear best match")
        elif use_model and calls < max_model_calls:
            calls += 1
            pick = _ask_model(phrase, opts, visitor)
            if pick["sku"]:
                row.update(status="matched", sku=pick["sku"], how="model chose: " + pick["source"])
            else:
                row.update(status="choose", sku=None, how=pick["source"])
        else:
            row.update(status="choose", sku=None, how="several items fit; pick one")
        out.append(row)
    return out
