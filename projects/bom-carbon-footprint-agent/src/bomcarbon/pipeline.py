"""Map -> compute -> narrate -> verify. Code owns numbers; the model maps ambiguous lines and phrases."""
from __future__ import annotations

import json
import re

from . import calc, llm, store, verify
from .cases import SCENARIO
from .factors import BY_ID, FACTORS
from .mapper import map_line

FAULT_TEXT = ("The product's total footprint is 41.2 kg CO2e. The largest contributor is the display "
              "(L12) at 0.9 kg, and supply chain risk is flagged on L99.")

MAP_SYSTEM = ("You map electronics bill-of-materials lines to emission-factor ids. Answer ONLY with a JSON "
              'array of {"line":"L06","factor":"<id from that line\'s options>","why":"<8 words>"}. '
              "Choose only from the options given for each line; if none fits use \"factor\":null.")
NARR_SYSTEM = ("You summarise a product carbon footprint in at most 3 sentences. Use only the numbers in "
               "FACTS, write them in kg CO2e, and cite line ids such as L07. Do not add any other number.")


def _options(m) -> list[dict]:
    pool = m.candidates if m.factor_id else [type("C", (), {"factor": f, "score": 0})() for f in FACTORS]
    return [{"id": c.factor.id, "name": c.factor.name} for c in pool]


def build_rows(sid: str, provider: str, visitor: str) -> tuple[list[dict], dict]:
    ov, ms = store.overrides(sid), store.masses(sid)
    rows, maps = [], {}
    for line in SCENARIO:
        m = map_line(line["text"])
        maps[line["id"]] = m
        rows.append({
            "id": line["id"], "text": line["text"], "qty": line["qty"], "supplier": line["supplier"],
            "factor_id": m.factor_id, "source": "rules", "confidence": m.confidence,
            "needs_review": m.needs_review, "evidence": m.evidence,
            "candidates": [{"id": c.factor.id, "name": c.factor.name, "score": c.score} for c in m.candidates[:4]],
            "mass_g": line["mass_g"], "mass_source": "bom" if line["mass_g"] is not None else "missing",
        })
    route = {"provider": provider, "tier": "offline", "label": "deterministic rules only", "note": "",
             "dropped_suggestions": []}
    if provider == "llm":
        _llm_map(rows, maps, route, visitor)
    for r in rows:
        if r["id"] in ov:
            r.update(factor_id=ov[r["id"]]["factor_id"], source="override", needs_review=False,
                     override=ov[r["id"]])
        if r["id"] in ms:
            r["mass_g"], r["mass_source"] = ms[r["id"]]["mass_g"], ms[r["id"]]["source"]
        if r["factor_id"] and r["mass_g"] is not None:
            r["kg_co2e"] = calc.line_kg(r["qty"], r["mass_g"], r["factor_id"])
            r["factor_name"] = BY_ID[r["factor_id"]].name
        else:
            r["kg_co2e"] = None
            r["factor_name"] = BY_ID[r["factor_id"]].name if r["factor_id"] else None
    return rows, route


def _parse_mapping(text: str, todo: list[dict], maps: dict) -> list | None:
    m = re.search(r"\[.*\]", text, re.DOTALL)
    if m:
        try:
            arr = json.loads(m.group(0))
            if isinstance(arr, list):
                return arr
        except ValueError:
            pass
    out = []
    for r in todo:
        ids = [o["id"] for o in _options(maps[r["id"]])]
        hit = re.search(rf"\b{r['id']}\b[^\n]*", text)
        found = [i for i in ids if hit and re.search(rf"(?<![A-Z-]){re.escape(i)}(?![A-Z-])", hit.group(0))]
        if found:
            out.append({"line": r["id"], "factor": found[0], "why": "model, free-text reply"})
    return out or None


def _llm_map(rows, maps, route, visitor):
    todo = [r for r in rows if r["needs_review"]]
    if not todo:
        route["note"] = "no ambiguous lines; the model was not needed"
        return
    prompt = "\n".join(f'{r["id"]}: "{r["text"]}" options={json.dumps(_options(maps[r["id"]]))}' for r in todo)
    try:
        res = llm.chat(MAP_SYSTEM, prompt, visitor, 300)
    except llm.LLMUnavailable as e:
        route["note"] = f"model unavailable ({e}); rules answered"
        return
    route["tier"], route["label"] = res["tier"], res["label"] or res["tier"]
    arr = _parse_mapping(res["text"], todo, maps)
    if arr is None:
        route["note"] = "model reply could not be read; rules answered"
        return
    by_id = {r["id"]: r for r in rows}
    for item in arr if isinstance(arr, list) else []:
        if not isinstance(item, dict):
            continue
        r = by_id.get(str(item.get("line")))
        fid = item.get("factor")
        if r is None or fid is None:
            continue
        allowed = {o["id"] for o in _options(maps[r["id"]])}
        if fid not in allowed:
            route["dropped_suggestions"].append({"line": r["id"], "factor": str(fid)})
            continue
        r.update(factor_id=fid, source="llm", confidence=0.5, needs_review=True,
                 llm_why=str(item.get("why", ""))[:80])


def summarize(rows: list[dict]) -> dict:
    t = calc.totals(rows)
    t["lines"] = len(rows)
    t["missing"] = sum(1 for r in rows if r["kg_co2e"] is None)
    t["estimated"] = sum(1 for r in rows if str(r["mass_source"]).startswith("estimate"))
    t["needs_review"] = sum(1 for r in rows if r["needs_review"])
    return t


def allowed_numbers(rows: list[dict], t: dict) -> dict[str, float]:
    a = {"total": t["total_kg"]}
    a.update({f"line {r['id']}": r["kg_co2e"] for r in rows if r["kg_co2e"] is not None})
    a.update({f"category {k}": v for k, v in t["by_category"].items()})
    return a


def offline_narration(rows: list[dict], t: dict) -> str:
    done = [r for r in rows if r["kg_co2e"] is not None]
    top = sorted(done, key=lambda r: -r["kg_co2e"])[:2]
    s = f"Total footprint is {t['total_kg']:g} kg CO2e over {len(done)} computed lines"
    if top:
        s += f", led by {top[0]['id']} at {top[0]['kg_co2e']:g} kg" + (
            f" and {top[1]['id']} at {top[1]['kg_co2e']:g} kg" if len(top) > 1 else "")
    s += f". {t['missing']} line(s) have no mass yet and {t['needs_review']} need a human mapping review."
    return s


def narrate(rows, t, provider, visitor, inject_fault=False) -> dict:
    ids = {r["id"] for r in rows}
    label, tier = "deterministic template", "offline"
    if inject_fault:
        text, label, tier = FAULT_TEXT, "deliberately wrong sample output", "injected"
    elif provider == "llm":
        facts = {"total_kg": t["total_kg"], "missing_lines": t["missing"], "needs_review": t["needs_review"],
                 "top_lines": [{"id": r["id"], "kg": r["kg_co2e"]} for r in
                               sorted((r for r in rows if r["kg_co2e"] is not None),
                                      key=lambda r: -r["kg_co2e"])[:3]]}
        try:
            res = llm.chat(NARR_SYSTEM, "FACTS: " + json.dumps(facts), visitor, 160)
            text, tier, label = res["text"].strip(), res["tier"], res["label"] or res["tier"]
        except llm.LLMUnavailable as e:
            text, label = offline_narration(rows, t), f"template (model unavailable: {e})"
    else:
        text = offline_narration(rows, t)
    check = verify.check_narration(text, ids, allowed_numbers(rows, t), t["total_kg"])
    return {"raw": text, "label": label, "tier": tier, **check}


def analyze(sid: str, provider: str, visitor: str, inject_fault: bool = False) -> dict:
    rows, route = build_rows(sid, provider, visitor)
    t = summarize(rows)
    n = narrate(rows, t, provider, visitor, inject_fault)
    store.log(sid, "analyze", {"provider": provider, "tier": route["tier"], "total_kg": t["total_kg"],
                               "narration_ok": n["ok"]})
    return {"rows": rows, "totals": t, "route": route, "narration": n}
