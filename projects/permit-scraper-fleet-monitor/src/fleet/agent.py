"""Diagnose a failing scraper and propose a repair. Code verifies; a person merges."""

from __future__ import annotations

import copy
import json
import re

from bs4 import BeautifulSoup

from . import portals, scrape
from .llm import gateway_chat

SYNONYMS = {
    "permit_no": ("permit #", "permit no", "permit number"),
    "issued": ("issued", "issue date"),
    "type": ("type", "permit type"),
    "address": ("address", "site address"),
    "valuation": ("valuation", "job value", "project value", "fee paid"),
}
MONEY = re.compile(r"\$[\d,]+")


def columns(html: str) -> tuple[str | None, dict[str, dict]]:
    """Find the repeating row element and describe each labelled cell in it."""
    soup = BeautifulSoup(html, "html.parser")
    cell = soup.find(attrs={"data-label": True})
    if not cell or not cell.parent.get("class"):
        return None, {}
    row = cell.parent
    row_sel = f"{row.name}.{row['class'][0]}"
    cols = {}
    for c in row.find_all(attrs={"data-label": True}, recursive=False):
        value = c.find("b")
        sel = f".{c['class'][0]}" + (" b" if value else "")
        cols[c["data-label"]] = {"sel": sel, "sample": (value or c).get_text(strip=True)}
    return row_sel, cols


def build_spec(base: dict, row_sel: str, cols: dict, mapping: dict[str, str], date_fmt: str) -> dict:
    spec = copy.deepcopy(base)
    spec["row"] = row_sel
    for field, label in mapping.items():
        fmt = {"issued": date_fmt, "valuation": "money"}.get(field, "text")
        spec["fields"][field] = {"sel": cols[label]["sel"], "fmt": fmt}
    return spec


def rule_mappings(cols: dict) -> list[dict[str, str]]:
    """Every way the labels could map onto the schema, in page order. The contract picks."""
    by_label = {label.lower(): label for label in cols}
    base, money = {}, []
    for field, names in SYNONYMS.items():
        hits = [by_label[n] for n in names if n in by_label]
        if field == "valuation":
            money = [lbl for lbl in cols if lbl in hits and MONEY.fullmatch(cols[lbl]["sample"])]
        elif hits:
            base[field] = hits[0]
    if len(base) < 4:
        return []
    return [{**base, "valuation": m} for m in money]


def model_mapping(cols: dict, visitor: str) -> tuple[dict | None, str]:
    sample = {label: c["sample"] for label, c in cols.items()}
    out = gateway_chat(
        "Map scraped column labels to schema fields. Answer with one JSON object only.",
        f"Columns with a sample value: {json.dumps(sample)}\nSchema fields: {', '.join(scrape.FIELDS)}. "
        "valuation is the cost of the construction job, not a fee. JSON of field to column label:",
        visitor=visitor, max_tokens=110, timeout=45.0)
    if out is None:
        return None, "No model configured; candidates come from the rules writer."
    if "error" in out:
        return None, f"Model did not answer ({out['error']}); candidates come from the rules writer."
    who = f"{out.get('tier') or 'model'}: {out.get('label') or ''} in {out['ms']} ms"
    match = re.search(r"\{.*\}", out["text"], re.S)
    try:
        got = json.loads(match.group(0)) if match else None
    except ValueError:
        got = None
    if not isinstance(got, dict) or any(not isinstance(got.get(f), str) or got.get(f) not in cols
                                        for f in scrape.FIELDS):
        return None, f"Model answer ({who}) was not a usable mapping and was discarded."
    return {f: got[f] for f in scrape.FIELDS}, f"Model proposed a mapping ({who}). It faces the same contract."


def diff(old: dict, new: dict) -> list[str]:
    def flat(s: dict) -> dict:
        out = {"row": s["row"], "fetch.delay_s": s["fetch"]["delay_s"]}
        for k, f in s["fields"].items():
            out[f"{k}.selector"] = f["sel"]
            out[f"{k}.format"] = f["fmt"]
        return out

    a, b = flat(old), flat(new)
    return [line for k in a if a[k] != b[k] for line in (f"- {k}: {a[k]}", f"+ {k}: {b[k]}")]


def investigate(county: str, spec: dict, change: str, use_model: bool = True, visitor: str = "") -> dict:
    res, rows = scrape.run(county, spec, change)
    checks = scrape.contract(county, res.status, rows)
    failed = {c["id"] for c in checks if not c["ok"]}
    trail = [f"Ran the current scraper: {len(rows)} rows, HTTP {res.status}.",
             "Failed checks: " + (", ".join(c["title"] for c in checks if not c["ok"]) or "none") + "."]
    result = {"county": county, "trail": trail, "attempts": [], "proposal": None, "escalate": None}
    if not failed:
        result["diagnosis"] = "Nothing to fix."
        return result

    def attempt(candidate: dict, source: str, what: str) -> bool:
        r, got = scrape.run(county, candidate, change)
        cks = scrape.contract(county, r.status, got)
        ok = scrape.passed(cks)
        result["attempts"].append({"source": source, "what": what, "ok": ok,
                                   "failed": [f"{c['title']}: {c['evidence']}" for c in cks if not c["ok"]]})
        if ok:
            result["proposal"] = {"spec": candidate, "diff": diff(spec, candidate), "checks": cks,
                                  "source": source, "rows": got[:4], "row_count": len(got)}
        return ok

    if res.status == 429:
        result["diagnosis"] = "The portal is rate limiting. The parser is fine; the fetch is too fast."
        slower = copy.deepcopy(spec)
        slower["fetch"]["delay_s"] = 6
        attempt(slower, "rules", "Wait 6 s between requests (portal asked for Retry-After: 5)")
        return result
    if re.search(r"captcha|sign in", res.body, re.I):
        result["diagnosis"] = "The portal now asks for a login and a CAPTCHA."
        result["escalate"] = ("No code change proposed. An agent should not get around a CAPTCHA or invent "
                              "credentials. A person needs to request an account or a bulk-data export.")
        return result

    row_sel, cols = columns(res.body)
    if not row_sel:
        result["diagnosis"] = "No labelled records found on the page."
        result["escalate"] = "The agent cannot read this page. Handed to a person."
        return result
    if not rows:
        result["diagnosis"] = "The page was redesigned: the old selectors match nothing."
    elif "window" in failed:
        result["diagnosis"] = "The page parses, but dates are wrong: day and month look swapped."
    else:
        result["diagnosis"] = "The page parses and returns HTTP 200, but valuations are not the same quantity."

    candidates = []
    if use_model:
        mapping, note = model_mapping(cols, visitor)
        trail.append(note)
        if mapping:
            candidates.append(("model", mapping))
    candidates += [("rules", m) for m in rule_mappings(cols)]
    for source, mapping in candidates:
        for date_fmt in ("date_mdy", "date_dmy"):
            cand = build_spec(spec, row_sel, cols, mapping, date_fmt)
            what = (f"valuation from '{mapping['valuation']}', dates "
                    f"{'month/day' if date_fmt == 'date_mdy' else 'day/month'}")
            if attempt(cand, source, what):
                trail.append(f"Candidate {len(result['attempts'])} passes all checks. Waiting for review.")
                return result
    result["escalate"] = "No candidate passed the contract. Nothing is offered for merge."
    return result


def bad_rows(county: str, rows: list[dict]) -> int:
    """Rows that differ from what the portal really published (known because the portals are ours)."""
    truth = {r["permit_no"]: r for r in portals.records(county)}
    return sum(1 for r in rows if truth.get(r.get("permit_no")) != r)
