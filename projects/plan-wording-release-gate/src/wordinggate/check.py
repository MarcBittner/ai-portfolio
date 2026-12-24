"""Put the questions with known answers to the assistant and decide whether the build may go live."""
from __future__ import annotations

import re
import time
from collections.abc import Sequence

from .answer import AMOUNT, IN_FORCE, LATEST, Settings, ask, subject, tokens
from .documents import Document, Unit
from .wording import governing, history

RIGHT, WRONG, OLD, PARTIAL, HANDED, STALE = "right", "wrong", "old wording", "incomplete", "handed over needlessly", "stale"
MISQUOTES = (WRONG, OLD, PARTIAL)
NAMES = {
    "wording": {"any": "Any document found", LATEST: "Latest wording of each section",
                IN_FORCE: "Wording in force on the date of service"},
    "cut": {"words": "Every 40 words", "section": "By section and table row"},
    "unsure": {"answer": "Answer anyway", "person": "Hand the question to a person"},
}


def says(text: str, words: str) -> bool:
    """Whole amounts only: "$12" is not in "$120 copay"."""
    return not words or bool(re.search(rf"(?<![\w$.,]){re.escape(words)}(?!\w|[.,]\d)", text, re.I))


def wording_behind(docs: Sequence[Document], test: dict) -> Unit | None:
    """The wording in force that decides a test. For a test that expects silence: wording that now names its subject."""
    where = test["group"], test["option"], test["date"]
    if not test["silent"]:
        return governing(docs, *where, test["basis"].split(" | ")[1]).unit
    terms = set(subject(test["question"]))
    for key in dict.fromkeys(u.key for d in docs if d.group == test["group"] for u in d.units
                             if terms <= set(tokens(f"{u.heading} {u.text}"))):
        unit = governing(docs, *where, key).unit
        if unit and terms <= set(tokens(f"{unit.heading} {unit.text}")):
            return unit
    return None


def score(test: dict, a: dict) -> tuple[str, str]:
    if test["silent"]:
        return (RIGHT, "") if a["handed_over"] else (WRONG, "The plan says nothing about this, and the assistant answered.")
    if a["handed_over"]:
        return HANDED, a["reason"]
    said = " ".join([a["value"], *a["conditions"]]).lower()
    if not says(said, test["value"]):
        return WRONG, f"Expected {test['value']}."
    if a["basis"] != test["basis"]:
        return OLD, f"The amount is right, but it is quoted from {a['cited']['doc']}, which does not govern this date."
    if not says(said, test["condition"]):
        return PARTIAL, f'The caller is not told: "{test["condition"]}".'
    return RIGHT, ""


def suggestion(test: dict, unit: Unit | None) -> dict:
    text = unit.cells.get(test["option"], unit.text) if unit else ""
    amount = AMOUNT.search(text)
    if unit and unit.cells:
        value, _, condition = text.partition(" after ")
        condition = f"after {condition}" if condition else ""
        if not condition:
            value, _, condition = text.partition(", ")
    else:
        value = amount[0] if amount else ""
        rule = re.search(r"prior authorization is required after visit \d+", text, re.I)
        condition = rule[0] if rule else test["condition"] if test["condition"].lower() in text.lower() else ""
    return {"suggested_value": value.strip(), "suggested_condition": condition.strip(), "now_text": text,
            "now_basis": unit.basis if unit else ""}


def _run(docs, tests, s, confirmed) -> tuple[list[dict], list[dict]]:
    results, stale = [], []
    for t in tests:
        test, now, refused = t, wording_behind(docs, t), ""
        basis = now.basis if now else ""
        c = confirmed.get(t["id"])
        # A confirmation given for other wording is worth nothing; the expert decides again.
        if c and now and c["basis"] == basis != t["basis"]:
            text = now.cells.get(t["option"], now.text)
            refused = "; ".join(f'"{c[k]}"' for k in ("value", "condition") if not says(text, c[k]))
            if not refused:
                test = {**t, "value": c["value"], "condition": c["condition"], "basis": basis, "silent": False}
        if basis != test["basis"]:
            key = now.key if t["silent"] else t["basis"].split(" | ")[1]
            stale.append({**t, **suggestion(t, now), "old_doc": t["basis"].split(" | ")[0],
                          "refused": f"The wording does not contain {refused}. Copy the words from it." if refused else "",
                          "history": history(docs, t["group"], t["option"], t["date"], key)})
            results.append({**t, "outcome": STALE, "why": "The wording behind this test changed.", "said": None})
            continue
        a = ask(docs, t["group"], t["option"], t["date"], t["question"], s)
        outcome, why = score(test, a)
        results.append({**test, "outcome": outcome, "why": why, "said": a})
    return results, stale


def run(docs: Sequence[Document], tests: Sequence[dict], s: Settings, compare_to: Settings | None = None,
        confirmed: dict | None = None, right_share: int = 90, misquotes: int = 0) -> dict:
    confirmed = confirmed or {}
    started = time.perf_counter()
    results, stale = _run(docs, tests, s, confirmed)
    took = (time.perf_counter() - started) * 1000
    types, reasons = [], []
    for option in dict.fromkeys(t["option"] for t in tests):
        rows = [r for r in results if r["option"] == option]
        n = {k: sum(r["outcome"] == k for r in rows) for k in (RIGHT, WRONG, OLD, PARTIAL, HANDED, STALE)}
        bad = sum(n[k] for k in MISQUOTES)
        why = []
        if bad > misquotes:
            why.append(f"{bad} of {len(rows)} callers would hear a wrong benefit (limit {misquotes})")
        if n[RIGHT] * 100 < right_share * len(rows):
            why.append(f"{n[RIGHT]} of {len(rows)} right (needs {right_share}%)")
        if n[STALE]:
            why.append("1 test answer rests on replaced wording" if n[STALE] == 1 else
                       f"{n[STALE]} test answers rest on replaced wording")
        types.append({"option": option, "tests": len(rows), "right": n[RIGHT], "wrong": n[WRONG], "old_wording": n[OLD],
                      "incomplete": n[PARTIAL], "handed_needlessly": n[HANDED], "stale": n[STALE], "misquoted": bad,
                      "passes": not why, "why": why})
        reasons += [f"{option}: {w}." for w in why]
    fixed, broke = [], []
    if compare_to and compare_to != s:
        before = {r["id"]: r["outcome"] for r in _run(docs, tests, compare_to, confirmed)[0]}
        fixed = [r["id"] for r in results if r["outcome"] == RIGHT != before[r["id"]]]
        broke = [r["id"] for r in results if before[r["id"]] == RIGHT != r["outcome"]]
    asked = [r["said"] for r in results if r["said"]]
    out = {"verdict": "hold" if reasons else "release", "reasons": reasons, "plan_types": types, "results": results,
           "stale": stale, "fixed": fixed, "broke": broke, "right": sum(t["right"] for t in types), "tests": len(results),
           "misquoted": sum(t["misquoted"] for t in types),
           "words_sent": round(sum(a["words_sent"] for a in asked) / max(len(asked), 1)),
           "ms_per_question": round(took / max(len(asked), 1), 2),
           "settings": {"wording": s.wording, "cut": s.cut, "unsure": s.unsure}}
    out["record"] = record(out, docs, right_share, misquotes, confirmed)
    return out


def record(r: dict, docs: Sequence[Document], right_share: int, misquotes: int, confirmed: dict) -> str:
    s = r["settings"]
    lines = [f"RELEASE CHECK: {r['verdict'].upper()}", "",
             f"Wording that may be quoted: {NAMES['wording'][s['wording']]}", f"Documents are cut: {NAMES['cut'][s['cut']]}",
             f"When a check fails: {NAMES['unsure'][s['unsure']]}",
             f"Limits for each plan type: {right_share}% right, {misquotes} misquoted", ""]
    lines += [f"{t['option']}: {t['right']} of {t['tests']} right, {t['misquoted']} misquoted, "
              f"{t['handed_needlessly']} handed over needlessly, {t['stale']} stale" for t in r["plan_types"]]
    if r["reasons"]:
        lines += ["", "Held because:", *[f"- {x}" for x in r["reasons"]]]
    stale = {x["id"] for x in r["stale"]}
    confirmed = {i: c for i, c in confirmed.items() if any(x["id"] == i and i not in stale and x["basis"] == c["basis"]
                                                           for x in r["results"])}
    if confirmed:
        lines += ["", "Test answers confirmed by the plan expert:",
                  *[f"- {i}: {c['value']}" + (f", {c['condition']}" if c["condition"] else "") + f" ({c['basis']})"
                    for i, c in confirmed.items()]]
    lines += ["", f"Documents read: {len(docs)}", *[f"- {d.name}, starts {d.effective}, signed {d.adopted}" for d in docs]]
    return "\n".join(lines)
