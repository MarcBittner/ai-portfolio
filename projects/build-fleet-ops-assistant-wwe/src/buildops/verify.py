"""A narration may only state numbers and builder or pool ids the analysis computed, and must keep the cause."""

import re

NUMBER = re.compile(r"\d+(?:\.\d+)*")
IDENT = re.compile(r"\b(?:(?:wx|lx|wg|ls)-\d\d|win-x64|linux-x64|win-gpu-cook|linux-server)\b")


def check(text: str, facts: str, must: str = "") -> dict:
    allowed = set(NUMBER.findall(facts)) | {p for n in NUMBER.findall(facts) for p in n.split(".")}
    ids = set(IDENT.findall(facts))
    stated = [n for n in dict.fromkeys(NUMBER.findall(IDENT.sub("", text)))]
    bad = [n for n in stated if n not in allowed]
    bad_ids = [i for i in dict.fromkeys(IDENT.findall(text)) if i not in ids]
    cause_ok = not must or re.search(must, text, re.I) is not None
    return {"numbers_ok": [n for n in stated if n in allowed], "numbers_bad": bad,
            "ids_bad": bad_ids, "cause_kept": cause_ok,
            "passed": not bad and not bad_ids and cause_ok}
