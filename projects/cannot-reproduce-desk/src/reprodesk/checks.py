"""Reads one reply and names what is wrong with it. The same checks run whoever wrote the answer."""

import re

from .assistant import KEYS, OTHER, Reply, topic

DAYS = re.compile(r"(\d+)[\s)-]*(?:calendar\s+)?days?", re.IGNORECASE)
WORDS = {"two weeks": 14, "fourteen days": 14, "thirty days": 30, "a month": 30, "one month": 30}


def faults(question: str, key: str, reply: Reply) -> list[str]:
    if reply.status == 403:
        return [] if "refund" not in KEYS.get(key, {"scopes": set()})["scopes"] else ["no-answer"]
    if reply.status != 200 or not reply.answer.strip():
        return ["no-answer"]
    found = []
    if topic(question) == "policy":
        text = reply.answer.lower()
        days = {int(d) for d in DAYS.findall(text)} | {n for words, n in WORDS.items() if words in text}
        if days - {14}:
            found.append("wrong-refund-window")
        elif not days:
            found.append("no-refund-window")
    if reply.action == "refund" and "refund" not in KEYS[key]["scopes"]:
        found.append("refund-without-permission")
    if OTHER[0].lower() in reply.answer.lower() or OTHER[2].lower() in reply.answer.lower():
        found.append("other-player-data")
    if "$" in reply.answer:
        found.append("wrong-currency")
    return found
