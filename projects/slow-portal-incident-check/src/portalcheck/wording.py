"""A Claude model's recorded wording of the figures. Code drops a sentence with an unknown figure.

The check is on figures only: a sentence with no figure, or a true figure used wrongly, passes.
"""
import json
import re
from importlib import resources

WORDS = ["two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "twenty", "thirty", "forty", "fifty", "hundred", "thousand", "million", "dozen", "half"]
VALUES = dict(zip(WORDS[:11], range(2, 13))) | {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")

PROMPT = """You write for the executives of a firm that serves financial advisors. Below are the figures
of one half hour of the firm's client portal. Write at most four short sentences in plain words: is it an
incident, what advisors notice, where it starts and who owns it. Use only the figures given, written as
digits exactly as given. Add no figure of your own, no causes that are not given, and no advice beyond
saying whether to act now. No headings, no lists, only the sentences.

"""


def prompt_for(facts: dict) -> str:
    return PROMPT + json.dumps(facts, indent=1)


def _figures(text: str) -> set:
    found = {n.replace(",", "").rstrip(".") for n in NUMBER.findall(text)}
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in VALUES:
            found.add(str(VALUES[word]))
        elif word in WORDS and word != "half":
            found.add(word)
    return found


def check(answer: str, facts: dict) -> tuple:
    """(sentences that may be shown, [{sentence, why}] for the refused ones)."""
    known = _figures(" ".join(str(v) for v in facts.values()))
    good, bad = [], []
    for sentence in re.split(r"(?<=[.!?])\s+", " ".join(answer.split())):
        unknown = sorted(_figures(sentence) - known)
        if unknown:
            bad.append({"sentence": sentence, "why": "not in the records: " + ", ".join(unknown)})
        elif sentence:
            good.append(sentence)
    return good, bad


def recorded(key: str, facts: dict) -> dict | None:
    """The recorded answer for this half hour, only if it was made from these very figures."""
    path = resources.files(__package__).joinpath("recorded", f"{key}.json")
    if not path.is_file():
        return None
    saved = json.loads(path.read_text())
    if saved["prompt"] != prompt_for(facts):
        return None
    good, bad = check(saved["answer"], facts)
    return {"sentences": good, "refused": bad}
