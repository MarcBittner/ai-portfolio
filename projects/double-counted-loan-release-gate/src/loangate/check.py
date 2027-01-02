"""The release check: every test question goes through the tools, and the answer is held against the golden file."""

import difflib
import json
from pathlib import Path

import anyio
import yaml
from mcp.shared.memory import create_connected_server_and_client_session as connect

from bankcount.count import Book
from loangate import tools
from loangate.db import ROOT

HERE = Path(__file__).resolve().parent
QUESTIONS = yaml.safe_load((ROOT / "golden" / "questions.yaml").read_text())
EXPECTED = json.loads((ROOT / "golden" / "expected.json").read_text())
PICKS = json.loads((HERE / "picks" / "picks.json").read_text())
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]
ASK_KEYS = ("measure", "split", "period", "county", "branch")


def diff(change: str) -> list[str]:
    old = (ROOT / "semantic" / "today.yml").read_text().splitlines()
    new = (ROOT / "semantic" / f"{change}.yml").read_text().splitlines()
    return list(difflib.unified_diff(old, new, "bank file today", "bank file proposed", n=4, lineterm=""))


async def call(session, name: str, arguments: dict) -> dict:
    result = await session.call_tool(name, {k: v for k, v in arguments.items() if v is not None})
    if result.isError:
        raise RuntimeError(result.content[0].text)
    return result.structuredContent


def shaped(figure: dict, measure: str) -> dict:
    """The tool's answer in the shape of the golden file."""
    def one(v):
        if measure == "late_share":
            return [v["late_cents"], v["balance_cents"]]
        return v["balance_cents"] if measure == "balance" else v["late_cents"]

    return {v["group"]: one(v) for v in figure["values"]}


async def ask_one(session, change: str, question: dict) -> dict:
    pick = PICKS["picks"][question["id"]]
    right = EXPECTED.get(question["id"])
    given, reason = None, None
    if pick["tool"] == "query_measure":
        figure = await call(session, "query_measure", {"change": change, **{k: pick[k] for k in ASK_KEYS}})
        if figure["answered"]:
            given = shaped(figure, pick["measure"])
        else:
            reason = figure["reason"]
    else:
        reason = "The model picked no measure: none of them answers this question."
    if given is None:
        outcome = "unanswered" if right is None else "could_not"
    elif given == right:
        outcome = "right"
    elif right is None or {k: pick[k] for k in ASK_KEYS} != question["ask"]:
        outcome = "wrong_pick"
    else:
        outcome = "wrong"
    return {"id": question["id"], "group": question["group"], "question": question["text"], "ask": question["ask"],
            "pick": pick, "given": given, "right": right, "reason": reason, "outcome": outcome}


async def parts(session, change: str) -> list[dict]:
    out = []
    for month in MONTHS:
        total = await call(session, "query_measure",
                           {"change": change, "measure": "balance", "split": "none", "period": month})
        split = await call(session, "query_measure",
                           {"change": change, "measure": "balance", "split": "county", "period": month})
        total = total["values"][0]["balance_cents"]
        by_county = sum(v["balance_cents"] for v in split["values"]) if split["answered"] else None
        out.append({"month": month, "total": total, "by_county": by_county,
                    "adds_up": None if by_county is None else by_county == total})
    return out


async def behind(session, change: str, book: Book, row: dict) -> dict | None:
    """The loans behind the deciding figure, each marked with how the second count sees it."""
    ask = row["ask"]
    rows = await call(session, "rows_behind", {"change": change, "county": ask["county"], "period": ask["period"]})
    if not rows["answered"]:
        return None
    belongs = {x["loan_id"] for x in book.loans(ask["period"], ask["county"])}
    return {"total": rows["total_rows"], "shown": len(rows["rows"]), "balance_cents": rows["balance_cents"],
            "late_cents": rows["late_cents"], "command": rows["command"], "sql": rows["sql"],
            "rows": [{**x, "in_right_figure": x["loan_id"] in belongs} for x in rows["rows"]]}


def tally(results: list[dict]) -> dict:
    groups = ("today", "county", "unanswerable")
    return {g: {o: sum(r["group"] == g and r["outcome"] == o for r in results)
                for o in ("right", "wrong", "unanswered", "could_not")} for g in groups}


async def run(change: str) -> dict:
    book = Book(ROOT / "data")
    async with connect(tools.server) as session:
        results = [await ask_one(session, change, q) for q in QUESTIONS]
        sums = await parts(session, change)
        wrong = [r for r in results if r["outcome"] == "wrong"]
        # A county question first: it is the one the change was made for.
        wrong.sort(key=lambda r: r["group"] != "county")
        decider = wrong[0] if wrong else next(r for r in results if r["group"] == "county")
        ask = decider["ask"]
        figure = await call(session, "query_measure", {"change": change, **ask})
        loans = await behind(session, change, book, decider)
    broken = [p for p in sums if p["adds_up"] is False]
    return {
        "change": change,
        "verdict": "stopped" if wrong or broken else "released",
        "deciding": {"question": decider["question"], "period": ask["period"], "county": ask["county"],
                     "measure": ask["measure"],
                     "given": decider["given"]["all"] if decider["given"] else None,
                     "right": decider["right"]["all"], "reason": decider["reason"], "outcome": decider["outcome"],
                     "command": figure["command"], "sql": figure["sql"], "loans": loans},
        "counts": tally(results),
        "wrong_picks": [r for r in results if r["outcome"] == "wrong_pick"],
        "found_by": {"golden": len(wrong), "parts": len(broken)},
        "parts": sums,
        "questions": results,
        "models": PICKS["models"],
    }


def test_change(change: str) -> dict:
    return anyio.run(run, change)
