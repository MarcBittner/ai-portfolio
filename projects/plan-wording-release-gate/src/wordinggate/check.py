"""Put the questions with known answers to the assistant and decide whether the build may go live."""
from __future__ import annotations

import re
import time
from collections.abc import Sequence

from .answer import AMOUNT, IN_FORCE, LATEST, Settings, ask
from .documents import Document
from .wording import governing, history

RIGHT, WRONG, OLD, PARTIAL, HANDED, STALE = "right", "wrong", "old wording", "incomplete", "handed over needlessly", "stale"
MISQUOTES = (WRONG, OLD, PARTIAL)
NAMES = {
    "wording": {"any": "Any document found", LATEST: "Latest wording of each section",
                IN_FORCE: "Wording in force on the date of service"},
    "cut": {"words": "Every 40 words", "section": "By section and table row"},
    "unsure": {"answer": "Answer anyway", "person": "Hand the question to a person"},
}


def score(test: dict, a: dict) -> tuple[str, str]:
    if test["silent"]:
        return (RIGHT, "") if a["handed_over"] else (WRONG, "The plan says nothing about this, and the assistant answered.")
    if a["handed_over"]:
        return HANDED, a["reason"]
    said = " ".join([a["value"], *a["conditions"]]).lower()
    if test["value"].lower() not in said:
        return WRONG, f"Expected {test['value']}."
    if a["basis"] != test["basis"]:
        return OLD, f"The amount is right, but it is quoted from {a['cited']['doc']}, which does not govern this date."
    if test["condition"].lower() not in said:
        return PARTIAL, f'The caller is not told: "{test["condition"]}".'
    return RIGHT, ""


def suggestion(docs: Sequence[Document], test: dict, key: str) -> dict:
    unit = governing(docs, test["group"], test["option"], test["date"], key).unit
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
        test = {**t, **{k: v for k, v in confirmed.get(t["id"], {}).items() if k in ("value", "condition", "basis")}}
        if not test["silent"]:
            key = t["basis"].split(" | ")[1]
            now = governing(docs, t["group"], t["option"], t["date"], key).unit
            if (now.basis if now else "") != test["basis"]:
                # A confirmation given for other wording is worth nothing; the expert decides again.
                old_doc = t["basis"].split(" | ")[0]
                stale.append({**t, **suggestion(docs, t, key), "old_doc": old_doc,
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
            why.append(f"{n[STALE]} test answers rest on replaced wording")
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
    if confirmed:
        lines += ["", "Test answers confirmed by the plan expert:",
                  *[f"- {i}: {c['value']}" + (f", {c['condition']}" if c["condition"] else "") + f" ({c['basis']})"
                    for i, c in confirmed.items()]]
    lines += ["", f"Documents read: {len(docs)}", *[f"- {d.name}, starts {d.effective}, signed {d.adopted}" for d in docs]]
    return "\n".join(lines)
