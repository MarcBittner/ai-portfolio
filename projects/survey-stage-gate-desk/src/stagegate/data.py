"""Invented evaluation results for five AI workstreams in a household health survey program."""

import random

LOCKED_ON = "2026-09-01"
EVALUATED_ON = "2026-12-01"

LANGUAGES = ("French", "Portuguese", "Hausa")


def _items(prefix, total, failures, unit):
    """`failures` is a list of (cause, count); the rest pass."""
    rows = [(False, cause) for cause, count in failures for _ in range(count)]
    rows += [(True, "")] * (total - len(rows))
    random.Random(prefix).shuffle(rows)
    return [{"id": f"{prefix}-{i:03d}", "unit": unit, "ok": ok, "cause": cause} for i, (ok, cause) in enumerate(rows, 1)]


def _share(key, label, target, items):
    return {"key": key, "label": label, "kind": "share", "target": target, "items": items}


def _gap(key, label, tolerance, old, new, n):
    return {"key": key, "label": label, "kind": "gap", "target": tolerance, "old": old, "new": new, "n": n}


WORKSTREAMS = [
    {
        "id": "report",
        "name": "Automated data-to-report production",
        "tool": "Drafts the tables and text of the country report from the tabulated survey file.",
        "budget": 640_000,
        "spent": 260_000,
        "inference_month": 2_100,
        "criteria": [
            _share(
                "figures",
                "Figures in the draft that match the tabulation",
                0.97,
                _items("FIG", 420, [("Unweighted count used in place of weighted", 2), ("Rounding", 1)], "figure"),
            ),
            _share(
                "cites",
                "Statements that point to the table they rest on",
                0.95,
                _items("CIT", 240, [("No table named", 3)], "statement"),
            ),
        ],
    },
    {
        "id": "ask",
        "name": "Natural-language data access",
        "tool": "Answers a ministry analyst's plain-language question from the survey indicators, or says it cannot.",
        "budget": 520_000,
        "spent": 215_000,
        "inference_month": 3_400,
        "criteria": [
            _share(
                "correct",
                "Questions answered with the right indicator, group and value",
                0.90,
                _items(
                    "ASK",
                    120,
                    [("Wrong age group", 6), ("Regional figure given as national", 3), ("Answered when it should decline", 2)],
                    "question",
                ),
            ),
        ],
    },
    {
        "id": "questionnaire",
        "name": "Multilingual questionnaire design",
        "tool": "Drafts questionnaire translations and checks each item against the source wording.",
        "budget": 450_000,
        "spent": 190_000,
        "inference_month": 900,
        "criteria": [
            _share(
                "French",
                "French items that pass back-translation review",
                0.90,
                _items("FRE", 80, [("Recall period changed", 1)], "item"),
            ),
            _share(
                "Portuguese",
                "Portuguese items that pass back-translation review",
                0.90,
                _items("POR", 80, [("Answer options reordered", 1)], "item"),
            ),
            _share(
                "Hausa",
                "Hausa items that pass back-translation review",
                0.90,
                _items(
                    "HAU",
                    80,
                    [("Health term has no local equivalent used", 11), ("Recall period changed", 5), ("Skip rule lost", 3)],
                    "item",
                ),
            ),
        ],
    },
    {
        "id": "fieldq",
        "name": "Field data quality",
        "tool": "Flags interviews that look rushed or invented so a supervisor can revisit the household.",
        "budget": 380_000,
        "spent": 170_000,
        "inference_month": 600,
        "criteria": [
            _share(
                "precision",
                "Flagged interviews confirmed as faulty on revisit",
                0.70,
                _items("FLG", 90, [("Small household, short interview is normal", 8), ("Tablet clock was wrong", 3)], "flag"),
            ),
            _share(
                "recall",
                "Faulty interviews found by audit that had been flagged",
                0.75,
                _items("AUD", 84, [("Answers copied from the household next door", 7)], "audit case"),
            ),
        ],
    },
    {
        "id": "measure",
        "name": "New measurement: phone follow-up interviews",
        "tool": "An automated phone interview replaces a face-to-face visit for four indicators.",
        "budget": 700_000,
        "spent": 310_000,
        "inference_month": 5_200,
        "criteria": [
            _gap("anc", "Four or more antenatal visits", 0.03, 0.612, 0.684, 2400),
            _gap("vacc", "Children fully vaccinated", 0.03, 0.548, 0.561, 2400),
            _gap("fever", "Child had fever in the last two weeks", 0.03, 0.221, 0.214, 2400),
            _gap("fp", "Use of modern family planning", 0.03, 0.337, 0.292, 2400),
        ],
    },
]
