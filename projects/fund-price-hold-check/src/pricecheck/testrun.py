"""Runs the comparison on the test month ends and counts it against the true causes written with them.

    python -m pricecheck.testrun            print today's counts
    python -m pricecheck.testrun --write F  also save them with every wrong case
"""

import json
import sys
from pathlib import Path

from . import engine, funds, words

BLIND = funds.DATA / "blind"
ANSWERS = funds.DATA / "blind_answers"
FIRST_RUN = funds.DATA / "first_run.json"


def _overlap(difference: engine.Difference, lines: set[str]) -> tuple[int, int]:
    return (sum(x.id in lines for x in difference.events), sum(x.id in lines for x in difference.others))


def _shown(line: engine.Line) -> str:
    parts = [line.id + ":", line.date.isoformat(), line.kind, line.security]
    if line.shares:
        parts.append(f"{line.shares:,} shares")
    if line.price:
        parts.append(f"at {line.price}")
    if line.amount:
        parts.append(words.money(line.amount))
    parts.append(f'"{line.text}"')
    return " ".join(p for p in parts if p)


def grade(month: engine.Month, answer: dict | None, truth: dict) -> tuple[dict, list[dict]]:
    result = engine.analyse(month, answer)
    counts = dict.fromkeys(("total", "explained", "wrong", "asked", "asked_without", "open", "open_rightly",
                            "missed", "extra", "rejected"), 0)
    counts["rejected"] = sum(d.assistant.verdict == "rejected" for d in result.differences)
    belongs: dict[int, list[dict]] = {}
    for item in truth["differences"]:
        lines = set(item["lines"])
        best = max(result.differences, key=lambda d: _overlap(d, lines), default=None)
        counts["total"] += 1
        if best is None or _overlap(best, lines) == (0, 0):
            counts["missed"] += 1
        else:
            belongs.setdefault(best.number, []).append(item)
    wrong = []
    for d in result.differences:
        items = belongs.get(d.number)
        if not items:
            counts["extra"] += 1
            continue
        true = {cause for item in items for cause in item["causes"]}
        n = len(items)
        if d.status == "explained":
            counts["explained"] += n
            if set(d.candidates[0].causes) != true:
                counts["wrong"] += n
                wrong.append({
                    "month": month.fund,
                    "lines": [_shown(month.line(i)) for i in d.cited],
                    "said": [engine.causes.NAMES[c] for c in d.candidates[0].causes],
                    "truth": [engine.causes.NAMES[c] for c in sorted(true)] or ["none of the seven causes"],
                    "happened": " ".join(item.get("note", "") for item in items),
                    "cents": str(engine.cents(d.candidates[0].effect)),
                    "differences": n,
                })
        elif d.status == "asked":
            counts["asked"] += n
            if not any(set(c.causes) == true for c in d.candidates):
                counts["asked_without"] += n
        else:
            counts["open"] += n
            counts["open_rightly"] += sum(not item["causes"] for item in items)
    return counts, wrong


def run(blind: Path = BLIND, answers: Path = ANSWERS) -> dict:
    total: dict = {}
    wrong: list[dict] = []
    months = sorted(p for p in blind.iterdir() if p.is_dir())
    for folder in months:
        truth = json.loads((folder / "truth.json").read_text())
        counts, cases = grade(funds.load(folder), funds.answer(folder.name, answers), truth)
        for key, value in counts.items():
            total[key] = total.get(key, 0) + value
        wrong += cases
    return {"months": len(months), "counts": total, "wrong_cases": wrong}


def line(counts: dict) -> str:
    return (f"Of {counts['total']} test differences: {counts['explained']} explained, {counts['wrong']} of them "
            f"wrong. {counts['asked']} asked. {counts['open']} left open.")


if __name__ == "__main__":
    outcome = run()
    print(line(outcome["counts"]))
    print(json.dumps(outcome["counts"]))
    if sys.argv[1:2] == ["--write"]:
        Path(sys.argv[2]).write_text(json.dumps(outcome, indent=1) + "\n")
