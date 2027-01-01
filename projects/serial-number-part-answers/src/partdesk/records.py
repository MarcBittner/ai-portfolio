"""The recorded runs, the checks on them and what their token counts cost."""

import json
from pathlib import Path

from . import checks, rules
from .catalog import PARTS
from .questions import QUESTIONS

FOLDER = Path(__file__).parent / "recorded"

CACHING_PAGE = "https://platform.claude.com/docs/en/build-with-claude/prompt-caching"
PRICES_OPENED = "December 31, 2026"
# US dollars per million input tokens, from the pricing table on CACHING_PAGE.
PRICES = {"claude-sonnet-5-6": {"base": 2.0, "write_5m": 2.5, "write_1h": 4.0, "read": 0.10}}


def load() -> dict[tuple[str, bool], dict]:
    runs = [json.loads(path.read_text()) for path in sorted(FOLDER.glob("*.json"))]
    return {(r["question_id"], r["skill"]): r for r in runs}


RUNS = load()


def cost(model: str, usage: dict) -> dict:
    """Input side only: what the counts cost with the cache, and had every token been sent at the base price."""
    price, writes = PRICES[model], usage["cache_creation"]
    cached = (
        usage["input_tokens"] * price["base"]
        + writes["ephemeral_5m_input_tokens"] * price["write_5m"]
        + writes["ephemeral_1h_input_tokens"] * price["write_1h"]
        + usage["cache_read_input_tokens"] * price["read"]
    ) / 1e6
    every = usage["input_tokens"] + usage["cache_creation_input_tokens"] + usage["cache_read_input_tokens"]
    return {"with_cache": cached, "no_cache": every * price["base"] / 1e6}


def view(serial: str, part_type: str, answer: str, calls: list[dict]) -> dict:
    """An answer as the page shows it: the order, why that number fits, and what the checks found."""
    order = checks.part_in(checks.line(answer, "ORDER"))
    part = PARTS.get(order)
    if part is None:
        fit = "No part number is ordered."
    else:
        verdict = "includes" if rules.fits(part, serial) else "does not include"
        fit = f"{order}, {part.part_type}: fits serial {rules.range_text(part)}, which {verdict} {serial}."
        older = [p.part_number for p in PARTS.values() if p.replaced_by == order]
        if part.replaced_by:
            fit += f" It has been replaced by {part.replaced_by}."
        elif older:
            fit += f" It replaces {', '.join(older)}."
    found = checks.check(serial, part_type, answer, calls)
    return {
        "order": order,
        "fit": fit,
        "prose": answer.split("ORDER:")[0].replace("**", "").strip(),
        "answer": answer,
        "calls": calls,
        "checks": found,
        "passed": all(c["ok"] for c in found),
        "expected": rules.expected(serial, part_type).order,
        "expected_reason": rules.expected(serial, part_type).reason,
    }


def run(question_id: str, skill: bool) -> dict:
    question, record = QUESTIONS[question_id], RUNS[(question_id, skill)]
    shown = view(question.serial, question.part_type, record["answer"], record["calls"])
    usage = record["usage"]
    return shown | {
        "model": record["model"],
        "prompt": record["prompt"],
        "usage": usage,
        "cost": cost(record["model"], usage),
        "seconds": record["duration_ms"] / 1000,
    }


def evaluation() -> dict:
    rows, totals = [], {}
    for skill in (True, False):
        side = {"right": 0, "of": 0, "only_replaced": 0, "with_cache": 0.0, "no_cache": 0.0, "seconds": 0.0,
                "input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 0}
        for qid in QUESTIONS:
            shown = run(qid, skill)
            failed = [c["name"] for c in shown["checks"] if not c["ok"]]
            side["of"] += 1
            side["right"] += shown["passed"]
            side["only_replaced"] += failed == ["no replaced part offered"]
            side["seconds"] += shown["seconds"]
            for key in ("with_cache", "no_cache"):
                side[key] += shown["cost"][key]
            for key in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
                side[key] += shown["usage"][key]
        totals["on" if skill else "off"] = side
    caught = None
    for qid, question in QUESTIONS.items():
        on, off = run(qid, True), run(qid, False)
        failed = {skill: [c["name"] for c in shown["checks"] if not c["ok"]] for skill, shown in
                  (("on", on), ("off", off))}
        rows.append({"id": qid, "label": question.label, "on": failed["on"], "off": failed["off"]})
        if caught is None and "part number" in failed["off"] and off["order"] and on["passed"]:
            caught = {"id": qid, "question": question.text, "expected": off["expected"],
                      "expected_reason": off["expected_reason"], "ordered": off["order"]}
    return {"rows": rows, "totals": totals, "caught": caught}
