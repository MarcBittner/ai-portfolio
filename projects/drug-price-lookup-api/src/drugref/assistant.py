"""Plain-language questions. Code picks the drug and date and calls the same lookup as the API with the caller's
role; a model may only word the reply, and the reply is shown only if it matches the record."""
import json
import os
import re
import urllib.request
from datetime import date

from . import db, handlers

SYSTEM = ("You answer a pharmacy team question using ONLY the record given. One or two sentences. For every price you "
          "state, also give its effective_date and source_file. Write prices with a $ sign, and every date as "
          "YYYY-MM-DD, never as a month name. Never mention anything not in the record.")
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december")
PRICE_LABELS = {"list_price": "list price", "plan_net_price": "plan net price"}


def money(value: str) -> str:
    return f"${float(value):,.2f}"


def find_drug(role: str, question: str) -> dict | None:
    drugs = db.read(role, "SELECT ndc, brand, generic FROM approved.drugs")
    low = question.lower()
    hits = [(len(name), d) for d in drugs for name in (d["brand"], d["generic"], d["ndc"])
            if re.search(rf"(?<![\w-]){re.escape(name.lower())}(?![\w-])", low)]
    return max(hits, key=lambda h: h[0])[1] if hits else None


def asked_date(question: str, fallback: date) -> date:
    iso = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", question)
    if iso:
        try:
            return date.fromisoformat(iso[1])
        except ValueError:
            return fallback
    named = re.search(rf"\b({'|'.join(MONTHS)})\s+(\d{{4}})\b", question.lower())
    if named and 2000 <= int(named[2]) <= 2100:
        return date(int(named[2]), MONTHS.index(named[1]) + 1, 1)
    return fallback


def prices_in(record: dict) -> dict:
    return {f: record[f] for f in PRICE_LABELS if record.get(f)}


def template(record: dict) -> str:
    name = f"{record['brand']} {record['strength']} {record['form']}"
    found = prices_in(record)
    if not found:
        return f"No price is on file for {name} as of {record['as_of']}."
    parts = [f"{PRICE_LABELS[f]} {money(p['unit_price'])} per unit, effective {p['effective_date']}, "
             f"from {p['source_file']}" for f, p in found.items()]
    return f"{name}, as of {record['as_of']}: " + "; ".join(parts) + "."


def problems(text: str, record: dict) -> list[str]:
    found = prices_in(record)
    low = text.lower()
    out = []
    allowed = {float(p["unit_price"]) for p in found.values()}
    stated = [float(a.replace(",", "")) for a in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)", text)]
    stray = [f"${a:,.2f}" for a in stated if a not in allowed]
    if stray:
        out.append(f"States an amount that is not in the record: {', '.join(stray)}")
    bare = re.sub(r"\$\s?\d[\d,]*(?:\.\d+)?|\d{4}-\d{2}-\d{2}|\d{5}-\d{4}-\d{2}|[\w.-]+\.csv", " ", low)
    for number in re.findall(r"\d+(?:\.\d+)?", record.get("strength", "")):
        bare = re.sub(rf"(?<![\d.]){re.escape(number)}(?=[\s-]?(mg|ml)\b)", " ", bare)
    asked = date.fromisoformat(record["as_of"])
    bare = bare.replace(f"{MONTHS[asked.month - 1]} {asked.year}", " ")
    if re.search(r"\d", bare):
        out.append("Contains a number with no $ sign or ISO date that cannot be checked")
    dates = {record["as_of"]} | {p[k] for p in found.values() for k in ("effective_date", "file_received")}
    wrong = [d for d in re.findall(r"\d{4}-\d{2}-\d{2}", text) if d not in dates]
    if wrong:
        out.append(f"States a date that is not in the record: {', '.join(wrong)}")
    for field, label in PRICE_LABELS.items():
        if field not in record and re.search(rf"\b{'net' if field == 'plan_net_price' else label}\b", low):
            out.append(f"Mentions a field this role is not approved for: {label}")
    if stated and not any(p["source_file"] in text for p in found.values()):
        out.append("Gives a price without naming its source file")
    if stated and not any(p["effective_date"] in text for p in found.values()):
        out.append("Gives a price without its effective date")
    if found and not stated:
        out.append("Leaves out the price")
    return out


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "drug-price-lookup-api"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def answer(role: str, question: str, as_of: date, visitor: str = "", live: bool = True, chat=gateway) -> dict:
    drug = find_drug(role, question)
    if not drug:
        return {"answer": "I can only answer about drugs in the price files. Name one by brand, generic or NDC.",
                "written_by": "Fixed reply", "note": "No drug recognised", "record": None}
    record = handlers.price_record(role, drug["ndc"], asked_date(question, as_of))
    note = "Model not used"
    wants_hidden = "plan_net_price" not in record and re.search(r"\bnet\b|contract|rebate", question.lower())
    if wants_hidden:
        note = "Your role is not approved for plan net prices"
    if live and prices_in(record) and not wants_hidden and (chat is not gateway or os.environ.get("LLM_GATEWAY_URL")):
        try:
            shown = dict(record, **{f: dict(p, unit_price=money(p["unit_price"])) for f, p in prices_in(record).items()})
            text, label = chat(SYSTEM, f"Question: {question}\nRecord: {json.dumps(shown)}", visitor)
            failures = problems(text, record)
            if not failures:
                return {"answer": text, "written_by": label, "note": "Passed every check against the record",
                        "record": record}
            note = "Model reply rejected: " + "; ".join(failures)
        except (OSError, RuntimeError, KeyError, ValueError):
            note = "Model unavailable"
    text = template(record)
    if wants_hidden:
        text += " Plan net prices are limited to pharmacy analysts."
    return {"answer": text, "written_by": "Template from the record", "note": note, "record": record}


def known() -> list[dict]:
    return json.loads((db.DATA / "known_answers.json").read_text())


def run_checks(live: bool = False, chat=gateway) -> dict:
    results = []
    for case in known():
        got = answer(case["role"], case["question"], date.fromisoformat(case["as_of"]), "known-answers", live, chat)
        record = got["record"] or {}
        said = got["answer"].replace(",", "")
        failures = [f"missing '{t}'" for t in case["must_say"] if t.replace(",", "") not in said]
        failures += [f"said '{t}'" for t in case["must_not_say"] if t.replace(",", "") in said]
        extra = sorted(set(record) - set(handlers.APPROVED_FIELDS[case["role"]]))
        if extra:
            failures.append(f"unapproved fields: {', '.join(extra)}")
        results.append({"question": case["question"], "role": case["role"], "as_of": case["as_of"],
                        "expected": ", ".join(case["must_say"]), "answer": got["answer"],
                        "written_by": got["written_by"], "passed": not failures, "failures": failures})
    return {"passed": sum(r["passed"] for r in results), "total": len(results), "results": results}
