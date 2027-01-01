"""Judges the 60 written days, and beside it the other good method: compare what each system
answers to each message. That one cannot see an alarm that no message causes."""
import json

from .data import CASES
from .door import play
from .report import compare


def cases() -> list[dict]:
    return json.loads(CASES.read_text())


def judge(case: dict) -> tuple[bool, bool]:
    """(every planted loss or delay found, anything reported at all)."""
    c = compare(play(case, case["new"]))
    seen = {(a.account, a.code, "lost") for a in c["lost"]} | {(o.account, o.code, "late") for o, _ in c["late"]}
    planted = {(x["account"], x["code"], x["what"]) for x in case["expect"]}
    return bool(planted) and planted <= seen, bool(seen)


def answers_differ(case: dict) -> bool:
    result = play(case, case["new"])

    def answers(system):
        # An answer is an alarm raised by a message; one raised by silence answers nothing.
        return {(a.account, a.code, a.seq) for a in system.alarms if a.seq is not None and a.opened >= case["start"]}

    return answers(result.old) != answers(result.new)


def figures() -> dict:
    kept = [c for c in cases() if c["half"] == "kept"]
    planted = [c for c in kept if c["expect"]]
    harmless = [c for c in kept if not c["expect"]]
    return {
        "planted": len(planted), "found": sum(judge(c)[0] for c in planted),
        "harmless": len(harmless), "refused": sum(judge(c)[1] for c in harmless),
        "found_by_answers": sum(answers_differ(c) for c in planted),
    }
