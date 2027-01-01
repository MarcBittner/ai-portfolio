"""One answer: the lead names the subjects, one specialist picks the clauses, one fills approved
sentences, and code checks the result. The log of the run is returned with it."""

import asyncio
import csv
import time
from dataclasses import asdict
from importlib import resources

from mcp import Client

from . import agents
from .check import HOLDING, check
from .orders import ORDERS, terms_of
from .server import SUBJECTS, build_server, call

QUESTIONS = {
    row["id"]: row for row in csv.DictReader(
        resources.files("refundcheck").joinpath("data/questions.tsv").read_text().splitlines(), delimiter="\t")
}
RECORDED = "recorded answer"


class NoRecording(Exception):
    pass


async def run_answer(client: Client, question_id: str, wording: str, run: int, on_prompt=None) -> dict:
    q = QUESTIONS[question_id]
    order_id, question = q["order"], q["question"]
    order = ORDERS[order_id]
    version = terms_of(order)
    steps: list[dict] = []

    def log(step, who, given, result, started=None, how=None):
        entry = {"step": step, "who": who, "input": given, "result": result, "terms": version.label}
        entry["ms"] = None if started is None else round((time.perf_counter() - started) * 1000, 2)
        entry["how"] = how or "run now"
        steps.append(entry)

    async def tool(who, name, arguments):
        started = time.perf_counter()
        result = await call(client, name, arguments)
        log(f"tool {name}", who, arguments, result, started)
        return result

    async def model(step, who, text, list_key, run=0):
        answer = on_prompt(text, run) if on_prompt else agents.lookup(text, run)
        if asyncio.iscoroutine(answer):
            answer = await answer
        value = answer.get(list_key) if isinstance(answer, dict) else None
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise NoRecording
        log(step, who, {"prompt_key": agents.key(text, run)}, {list_key: value}, how=RECORDED)
        return value

    order_info = await tool("lead agent", "get_order", {"order_id": order_id})
    drafted: list[str] = []
    missing = False
    try:
        subjects = await model("read the question", "lead agent", agents.lead_prompt(question), "subjects")
        found = await tool("clause finder", "find_clause",
                           {"order_id": order_id, "subjects": [s for s in subjects if s in SUBJECTS]})
        numbers = await model("pick the clauses", "clause finder",
                              agents.finder_prompt(question, order_info, found), "clauses")
        approved = await tool("sentence filler", "approved_sentences",
                              {"order_id": order_id, "clause_numbers": numbers, "wording": wording})
        drafted = await model("write the answer", "sentence filler",
                              agents.filler_prompt(question, order_info, approved), "sentences", run)
    except NoRecording:
        missing = True

    started = time.perf_counter()
    verdict = check(order, question, drafted)
    if missing:
        verdict.why = ["There is no recorded answer for exactly this question and these terms."]
        verdict.decision, verdict.buyer_text = "person", HOLDING[order["product"]]
    lines = [asdict(line) for line in verdict.lines]
    log("check every sentence", "code, not an agent", {"sentences": drafted},
        {"decision": verdict.decision, "stopped": [x["reason"] for x in lines if not x["ok"]], "why": verdict.why},
        started)
    handed = None
    if verdict.decision == "person":
        handed = await tool("lead agent", "hand_to_person",
                            {"order_id": order_id, "question": question, "reasons": verdict.why})
    return {
        "question_id": question_id, "question": question, "wording": wording, "run": run, "order": order_info,
        "terms": version.label, "decision": verdict.decision, "lines": lines, "why": verdict.why,
        "buyer_text": verdict.buyer_text, "handed_to": handed, "missing_recording": missing,
        "protocol": client.protocol_version, "steps": steps,
    }


async def answer(question_id: str, wording: str, run: int) -> dict:
    async with Client(build_server()) as client:
        return await run_answer(client, question_id, wording, run)


def decision_of(record: dict) -> tuple:
    return (record["decision"], tuple((x["text"], x["ok"], x["reason"]) for x in record["lines"]),
            tuple(record["why"]), record["buyer_text"])
