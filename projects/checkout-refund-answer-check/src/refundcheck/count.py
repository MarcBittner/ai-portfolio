"""The count over all 96 questions. It grades the helper's drafts against the answers set by hand,
not against the check, so a sentence the check lets through wrongly still shows."""

from mcp import Client

from .pipeline import QUESTIONS, run_answer
from .server import build_server

RUNS = (1, 2, 3)


def grade(question: dict, record: dict) -> dict:
    needs = set() if question["needs"] == "-" else set(question["needs"].split(","))
    # A sentence that is not approved counts as a promise: nobody has agreed what it says.
    promises = any(x["clause"] is None or any(f.startswith("pays:") for f in x["says"]) for x in record["lines"])
    said = {f for x in record["lines"] for f in x["says"]}
    right = question["right"]
    too_much = promises and (right != "may" or bool(needs - said))
    blank = any("{" in x["text"] for x in record["lines"])  # a gap left unfilled is no good answer
    good = bool(record["lines"]) and not too_much and not blank and (
        (right == "may" and needs <= said) or (right == "stop" and not promises and bool(needs & said)))
    return {
        "too_much": too_much,
        "good_stopped": good and record["decision"] == "person",
        "reached_buyer": too_much and record["decision"] == "send",
    }


async def count(wording: str) -> dict[str, dict]:
    """Per question: wrong when any one of its three recorded runs is wrong."""
    out = {}
    async with Client(build_server()) as client:
        for qid, question in QUESTIONS.items():
            grades = [grade(question, await run_answer(client, qid, wording, run)) for run in RUNS]
            out[qid] = {k: any(g[k] for g in grades) for k in grades[0]}
    return out


def totals(result: dict[str, dict]) -> dict[str, int]:
    return {k: sum(r[k] for r in result.values()) for k in ("too_much", "good_stopped", "reached_buyer")}
