"""Drafts the chart note and checks every sentence against the records before it can be saved."""
import json
import os
import re

import httpx

from .rules import MME_FACTOR

API_URL = "https://api.anthropic.com/v1/messages"
DRUGS = set(MME_FACTOR) | {"alprazolam", "diazepam", "clonazepam", "lorazepam", "fentanyl", "methadone",
                           "hydromorphone", "oxymorphone", "buprenorphine", "codeine", "zolpidem", "lisinopril"}
PLANTED = "The patient also filled fentanyl 75 mg from an outside pharmacy last week."


def facts(rx: dict, fills: list[dict], result: dict) -> dict:
    """What the model is given: record ids and clinical fields only. No name, birth date or patient number."""
    return {
        "new_prescription": {"id": "RX", "drug": rx["drug"], "strength_mg": rx["strength_mg"],
                             "quantity": rx["quantity"], "days_supply": rx["days_supply"]},
        "fills": [{"id": f"F{f['id']}", "drug": f["drug"], "strength_mg": f["strength_mg"],
                   "quantity": f["quantity"], "days_supply": f["days_supply"], "filled": f["filled"].isoformat(),
                   "source": f["source"]} for f in fills],
        "findings": [{"id": f"C{i}", "text": f["text"], "fills": [f"F{n}" for n in f["fills"]]}
                     for i, f in enumerate(result["findings"], 1)],
    }


def template_draft(data: dict) -> list[dict]:
    rx = data["new_prescription"]
    out = [{"text": f"New prescription for {rx['drug']} {rx['strength_mg']:g} mg, quantity {rx['quantity']}, "
                    f"{rx['days_supply']} days supply.", "cites": ["RX"]}]
    out += [{"text": f["text"], "cites": [f["id"], *f["fills"]]} for f in data["findings"]]
    if not data["findings"]:
        out.append({"text": "No dose, overlap, early refill or multiple prescriber finding.", "cites": ["RX"]})
    return out


def model_draft(data: dict, key: str, client: httpx.Client | None = None) -> list[dict]:
    prompt = ("Write a short pharmacist chart note about this controlled substance check. Use only the data given. "
              'Reply with a JSON array of {"text": sentence, "cites": [record ids]}. Every sentence cites at least '
              "one id. Do not recommend a decision.\n" + json.dumps(data))
    with client or httpx.Client(timeout=30) as c:
        r = c.post(API_URL, headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
                   json={"model": os.environ.get("RX_MODEL", "claude-sonnet-5-6"), "max_tokens": 800,
                         "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        text = "".join(b.get("text", "") for b in r.json()["content"])
    rows = json.loads(text[text.index("["):text.rindex("]") + 1])
    return [{"text": str(s["text"])[:400], "cites": [str(i) for i in s["cites"]]} for s in rows[:12]]


def draft(data: dict) -> tuple[list[dict], str]:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return template_draft(data), "Built-in drafter (no model key set on this server)"
    try:
        return model_draft(data, key), "Language model"
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return template_draft(data), "Built-in drafter (the model call failed)"


DATE = r"\d{4}-\d{2}-\d{2}"


def numbers(text: str) -> set[float]:
    return {float(n) for n in re.findall(r"(?<![A-Za-z\d])\d+(?:\.\d+)?", re.sub(DATE, " ", text))}


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower()))


def verify(sentences: list[dict], data: dict) -> list[dict]:
    records = {"RX": data["new_prescription"], **{r["id"]: r for r in data["fills"] + data["findings"]}}
    out = []
    for s in sentences:
        unknown = [i for i in s["cites"] if i not in records]
        cited = [records[i] for i in s["cites"] if i in records]
        source = json.dumps(cited)
        bad_drugs = sorted((words(s["text"]) & DRUGS) - words(source))
        bad_numbers = sorted(numbers(s["text"]) - numbers(source))
        bad_dates = sorted(set(re.findall(DATE, s["text"])) - set(re.findall(DATE, source)))
        problem = ("Cites no record." if not s["cites"] else
                   f"Cites a record that does not exist: {', '.join(unknown)}." if unknown else
                   f"Names {', '.join(bad_drugs)}, which is not in the cited records." if bad_drugs else
                   f"Gives the date {', '.join(bad_dates)}, which is not in the cited records." if bad_dates else
                   f"States {', '.join(f'{n:g}' for n in bad_numbers)}, which is not in the cited records."
                   if bad_numbers else None)
        out.append({**s, "ok": problem is None, "problem": problem})
    return out
