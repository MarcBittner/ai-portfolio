"""Asks the model which computed finding to look at first. Its answer is accepted only if it names a real finding id."""

import json
import re

from sre_pairing import model

SYSTEM = ("You pair with an SRE. You get findings computed by code, each with an id. Pick the one to look at first and say why in under 20 words. "
          'Answer with one JSON object only, for example {"first":"GC-LEAK","why":"memory never returns, so restarts only hide it"}.')


def first_look(result: dict, visitor: str = "") -> dict:
    fs = result["findings"]
    if not fs:
        return {"source": "code", "note": "nothing to rank: no findings"}
    default = fs[0]["id"]
    ids = {f["id"] for f in fs}
    out = model.chat(SYSTEM, "Findings:\n" + "\n".join(f"- {f['id']} ({f['severity']}): {f['text'][:110]}" for f in fs[:6]), 60, visitor)
    if out is None:
        return {"source": "code", "first": default, "note": "no gateway configured: the highest severity finding is first"}
    if "error" in out:
        return {"source": "code", "first": default, "note": f"model call failed ({out['error']}): the highest severity finding is first"}
    base = {"tier": out["tier"], "label": out.get("label", ""), "model": out.get("model", ""), "raw": out["text"][:300]}
    m = re.search(r"\{.*?\}", out["text"], re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        d = {}
    if d.get("first") in ids:
        return {**base, "source": "model, id checked", "first": d["first"], "why": str(d.get("why", ""))[:160]}
    return {**base, "source": "code", "first": default, "note": "model answer did not name a real finding id: the highest severity finding is first"}
