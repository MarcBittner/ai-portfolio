"""Supplier-data chaser. Policy is code; the model only drafts the request wording."""
from __future__ import annotations

from . import llm, store
from .cases import SCENARIO, SUPPLIERS
from .factors import BY_ID
from .mapper import map_line

MAX_ATTEMPTS = 2


def _template(supplier: str, line: dict) -> str:
    return (f"To {supplier}: please confirm the unit mass in grams for {line['id']} ({line['text']}), "
            f"quantity {line['qty']} per unit. Reply with the measured value and the datasheet reference.")


def _draft(requests: list[tuple[dict, str]], provider: str, visitor: str) -> tuple[dict, str, str]:
    drafts = {l["id"]: _template(s, l) for l, s in requests}
    if provider != "llm" or not requests:
        return drafts, "offline", "deterministic template"
    prompt = "\n".join(f'{l["id"]}|{s}|{l["text"]}' for l, s in requests)
    system = ("Write one polite, specific 2-sentence supplier email per input line asking for the unit mass in "
              "grams. Output one line per input as `<id>: <email>`; start each email with the line id in brackets.")
    try:
        res = llm.chat(system, prompt, visitor, 300)
    except llm.LLMUnavailable as e:
        return drafts, "offline", f"template (model unavailable: {e})"
    for raw in res["text"].splitlines():
        lid, _, body = raw.partition(":")
        lid = lid.strip().strip("*[] ")
        if lid in drafts and body.strip() and lid in body:
            drafts[lid] = body.strip()
    return drafts, res["tier"], res["label"] or res["tier"]


def chase(sid: str, provider: str, visitor: str) -> dict:
    have = store.masses(sid)
    todo = [l for l in SCENARIO if l["mass_g"] is None and l["id"] not in have]
    drafts, tier, label = _draft([(l, l["supplier"]) for l in todo], provider, visitor)
    steps, outcomes = [], []
    for l in todo:
        sup = SUPPLIERS[l["supplier"]]
        fac = BY_ID[map_line(l["text"]).factor_id]
        steps.append({"line": l["id"], "tool": "draft_request", "result": drafts[l["id"]]})
        answered = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            ok = sup["responds"] and l["id"] in sup["data"]
            steps.append({"line": l["id"], "tool": "ask_supplier", "attempt": attempt,
                          "result": f"{l['supplier']}: {sup['data'][l['id']]:g} g" if ok else
                          f"{l['supplier']}: no reply"})
            if ok:
                answered = sup["data"][l["id"]]
                break
        lo, hi = fac.mass_range_g
        if answered is not None and lo <= answered <= hi:
            store.set_mass(sid, l["id"], answered, "supplier")
            steps.append({"line": l["id"], "tool": "validate", "result": f"{answered:g} g within {lo:g}-{hi:g} g: accepted"})
            outcomes.append({"line": l["id"], "mass_g": answered, "source": "supplier", "flag": None})
            continue
        if answered is not None:
            steps.append({"line": l["id"], "tool": "validate",
                          "result": f"{answered:g} g outside {lo:g}-{hi:g} g for {fac.name}: rejected, escalate to a human"})
            flag = "supplier value implausible"
        else:
            steps.append({"line": l["id"], "tool": "validate", "result": "no usable answer after "
                          f"{MAX_ATTEMPTS} attempts: category default used, marked as estimate"})
            flag = "no supplier reply"
        store.set_mass(sid, l["id"], fac.default_mass_g, "estimate")
        outcomes.append({"line": l["id"], "mass_g": fac.default_mass_g, "source": "estimate", "flag": flag})
    store.log(sid, "chase", {"lines": [o["line"] for o in outcomes], "tier": tier,
                             "estimates": [o["line"] for o in outcomes if o["source"] == "estimate"]})
    return {"steps": steps, "outcomes": outcomes, "draft_route": {"tier": tier, "label": label}}
