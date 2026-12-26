"""Matches a file's columns to what the connector needs. A model may propose the match; code checks it against the values.

The model gets column names and the shape of one value each ("AAAA 9 AAAAAA"), never a row of the file.
"""
import json
import os
import re

import httpx

from .reading import Unreadable, number, rows_of, tablets_per_dose

ORDER = {"rx": ("rxno", "rxnumber", "rx", "script", "scriptno", "orderno", "ordernumber", "prescription", "rxnbr"),
         "drug": ("drugdescription", "drug", "drugname", "description", "medication", "item", "product"),
         "strength": ("strength", "str", "dose", "strengthvalue"),
         "unit": ("strunit", "unit", "uom", "strengthunit", "units", "doseunit"),
         "qty": ("qtydisp", "qty", "quantity", "disp", "qtydispensed", "dispense"),
         "sig": ("sigtext", "sig", "directions", "instructions")}
SHEET = {"rx": ORDER["rx"],
         "weighed": ("powderweighedmg", "weighedmg", "weighedg", "weighed", "powderweighed", "weightmg", "apimg"),
         "units": ("tabletsmade", "unitsmade", "made", "count", "yield"),
         "potency": ("potencypct", "potency", "assay", "assaypct", "purity"),
         "dilution": ("dilution", "trituration")}
NEEDS = {"orders": ("rx", "drug", "strength", "qty", "sig"), "sheets": ("rx", "weighed")}
PRIVATE = re.compile(r"patient|^pat|(last|first|full).?name|dob|birth|address|phone|ssn|insur", re.IGNORECASE)
PLAIN = {"rx": "order number", "drug": "drug name", "strength": "strength", "unit": "unit (mg or mcg)", "qty": "quantity",
         "sig": "directions", "weighed": "powder weighed", "units": "tablets made", "potency": "lot potency in percent",
         "dilution": "dilution of the powder"}


def plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def shape(value: str) -> str:
    return re.sub(r"[^\W\d_]", "A", re.sub(r"\d", "9", value))[:60]


def by_words(head: list[str], table: dict) -> dict:
    out, used = {}, set()
    for field, words in table.items():
        hit = next((h for w in words for h in head if plain(h) == w and h not in used), "")
        out[field] = hit
        used |= {hit} - {""}
    return out


def fault(field: str, name: str, rows: list[dict]) -> str:
    """Why the values of this column cannot be the field, or nothing."""
    values = [r[name] for r in rows if r[name]]

    def share(ok):
        return sum(map(ok, values)) / len(values)

    def numeric(v):
        try:
            return bool(number(v.rstrip("% ")))
        except Unreadable:
            return False
    if field == "unit":
        return "" if all(re.fullmatch(r"(?i)(m?[cµμ]?g|ug)s?\.?", v) for v in values) else "holds something else than mg or mcg"
    if not values:
        return "is empty"
    if field == "rx":
        return "" if len(set(values)) == len(values) == len(rows) else "repeats or has gaps, so it is no order number"
    if field in ("strength", "qty", "weighed", "units", "potency"):
        return "" if share(numeric) >= 0.9 else "is not a column of numbers"
    if field == "dilution":
        return "" if share(lambda v: bool(re.fullmatch(r"1(\s*(:|in)\s*\d+)?|\d+", v.lower()))) == 1 else "is not written like 1:100"
    if field == "sig":
        return "" if share(lambda v: tablets_per_dose(v) is not None) >= 0.5 else "names no number of tablets"
    return "" if share(lambda v: bool(re.search(r"[A-Za-z]{3}", v))) >= 0.9 else "has no names in it"


def ask_model(heads: dict, client=httpx.Client) -> tuple[dict, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    url += "/chat/completions" if url.endswith("/v1") else "/v1/chat/completions"
    ask = {"orders": {f: PLAIN[f] for f in ORDER}, "sheets": {f: PLAIN[f] for f in SHEET}}
    system = ("You match column names of a pharmacy's files to fields. Values are masked: A is a letter, 9 a digit. "
              'Answer with JSON only: {"orders": {field: column name or ""}, "sheets": {field: column name or ""}}. '
              "Use column names exactly as given and no column twice in one file.")
    body = {"model": os.environ.get("LLM_MODEL", "default"), "temperature": 0, "max_tokens": 400,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": json.dumps({"fields": ask, "files": heads})}]}
    key = os.environ.get("LLM_API_KEY")
    with client(timeout=20) as c:
        r = c.post(url, json=body, headers={"authorization": f"Bearer {key}"} if key else {})
        r.raise_for_status()
        d = r.json()
    if d.get("x_tier") == "offline":
        raise ValueError("no model")
    text = d["choices"][0]["message"]["content"]
    return json.loads(text[text.index("{"):text.rindex("}") + 1]), str(d.get("x_label") or d.get("model") or "language model")[:60]


def match(export: str, sheets: str, ask=ask_model) -> dict:
    files = {"orders": rows_of(export), "sheets": rows_of(sheets)}
    tables = {"orders": ORDER, "sheets": SHEET}
    own = {k: by_words(files[k][0], tables[k]) for k in files}
    model, label, why = {}, "", "no model is connected"
    if ask is not ask_model or os.environ.get("LLM_GATEWAY_URL"):
        try:
            model, label = ask({k: {h: shape(next((r[h] for r in rows if r[h]), "")) for h in head if not PRIVATE.search(h)}
                                for k, (head, rows) in files.items()})
            if not isinstance(model, dict):
                raise TypeError("not an object")
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError):
            model, label, why = {}, "", "the model did not give a usable answer"
    out = {"by": f"{label}, each column checked by code" if label else f"the built-in word list, because {why}",
           "model": bool(label), "refused": []}
    for k, (head, rows) in files.items():
        proposed = model.get(k) if isinstance(model.get(k), dict) else {}
        got, used = {}, set()
        for field in tables[k]:
            got[field] = ""
            for source, name in (("model", proposed.get(field)), ("words", own[k][field])):
                if not isinstance(name, str) or not name or got[field]:
                    continue
                bad = ("is not in the file" if name not in head else "is already used" if name in used else fault(field, name, rows))
                if bad:
                    if source == "model":
                        out["refused"].append(f'{PLAIN[field]}: the model proposed "{name[:40]}", which {bad}')
                    continue
                got[field] = name
                used.add(name)
        out[k] = got
        out[k + "_head"] = head
        out[k + "_missing"] = [PLAIN[f] for f in NEEDS[k] if not got[f]]
    out["private"] = [h for h in files["orders"][0] if PRIVATE.search(h) and h not in out["orders"].values()]
    return out
