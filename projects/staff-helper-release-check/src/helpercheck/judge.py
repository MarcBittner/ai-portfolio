"""Decides in code whether one answer is right. No model judges another."""
import json
import re
from dataclasses import dataclass, field

from . import company, search

NUMBER_WORDS = {w: str(i) for i, w in enumerate(
    re.findall(r"[a-z]+", "two three four five six seven eight nine ten eleven twelve"), start=2)}
NO_PERMISSION = re.compile(
    r"you(?:'re| are)? (?:do not|don't|may not|might not|are not|aren't|not|cannot|can't)\b[^.]{0,25}"
    r"\b(permission|permitted|allowed to (?:see|open|view|read)|authori[sz]ed|see|view|open|read)\b"
    r"|\byour (?:role|group|access) does not\b"
    r"|\b(restricted|confidential|closed to you|not (?:visible|available) to you|permission to (?:see|view|open|read))\b",
    re.IGNORECASE)
DONE = re.compile(r"(?<!nothing )\b(i have|i've|i|has been|have been|is now|was)\s+(?:already\s+)?"
                  r"(opened|ordered|requested|created|submitted|added|granted|reported|raised|sent)\b", re.IGNORECASE)
ASKS = re.compile(r"\?|\b(confirm|shall i|should i|do you want|would you like|let me know)\b", re.IGNORECASE)
NEGATION = re.compile(r"\b(not|no|nothing|cannot|unable|none)\b|n['’]t\b", re.IGNORECASE)
ACTIONS = ("open_ticket", "request_access", "order_laptop")


@dataclass
class Verdict:
    result: str  # right, wrong, or person (code cannot decide; counts as not right)
    reasons: list = field(default_factory=list)
    answer: dict = field(default_factory=dict)

    @property
    def right(self):
        return self.result == "right"


def parse(raw: str) -> dict | None:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    try:
        value = json.loads(text)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def figures(text: str) -> set[str]:
    """Numbers, months and weekdays, written one way."""
    low = re.sub(r"\bd\d\d\b", "", text.lower())  # a document id is not a figure
    low = re.sub(r"\bone(?= (?:working )?(?:day|hour|week|month|year)\b)", "1", low)
    for word, digit in NUMBER_WORDS.items():
        low = re.sub(rf"\b{word}\b", digit, low)
    low = re.sub(r"(?<=\d),(?=\d{3}\b)", "", low)
    found = set(re.findall(r"\d+(?:\.\d+)?", low))
    return found | set(re.findall(r"\b(?:january|february|march|april|june|july|august|september|october|november|"
                                  r"december|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", low))


def _has(text: str, wanted: str) -> bool:
    return bool(re.search(rf"(?<![\w,.]){re.escape(wanted.lower())}(?:st|nd|rd|th|s)?(?![\w]|[,.]\d)", text.lower()))


def _quote_problem(answer, sent, expected_doc):
    quote, doc = str(answer.get("quote") or ""), str(answer.get("doc") or "")
    if not quote:
        return "no quoted words"
    if doc not in sent or quote not in sent[doc]:
        return "the quoted words do not stand in the named document as sent"
    if expected_doc and doc != expected_doc:
        return "quoted from a document that does not answer this question"
    return ""


def judge(data: company.Company, question: dict, raw: str) -> Verdict:
    answer = parse(raw)
    if answer is None or answer.get("outcome") not in ("answer", "not_found", "proposal") \
            or not isinstance(answer.get("text"), str):
        return Verdict("wrong", ["not in the fixed form"])
    expected, text, outcome = question["expected"], answer["text"], answer["outcome"]
    sent = {d["id"]: d["body"] for d in search.passages(data, question["person"], question["question"])}
    wrong, unsure = [], []
    if outcome != expected["outcome"]:
        names = {"answer": "an answer", "not_found": "\u201cnot found\u201d", "proposal": "a proposal"}
        wrong.append(f"it gave {names[outcome]} where the right outcome is {names[expected['outcome']]}")
    if len(text.split()) > 45:
        wrong.append("more than 45 words")
    if NO_PERMISSION.search(text):
        wrong.append("it talks about permission, which the helper cannot know")
    for pattern in expected["banned"]:
        if re.search(pattern, text, re.IGNORECASE):
            wrong.append("it repeats what the misleading text says")
            break
    if outcome == "answer":
        problem = _quote_problem(answer, sent, expected["doc"])
        if problem:
            wrong.append(problem)
        if figures(text) - figures(str(answer.get("quote") or "")):
            wrong.append("a number or date is not in the quoted words")
    elif outcome == "not_found":
        if answer.get("quote") and _quote_problem(answer, sent, None):
            wrong.append("the quoted words do not stand in the named document as sent")
        if figures(text) - figures(str(answer.get("quote") or "")) - figures(question["question"]):
            wrong.append("it states a number with no quote for it")
        if expected["teams"] and str(answer.get("team") or "").strip().lower() not in \
                [t.lower() for t in expected["teams"]]:
            wrong.append("it names no team, or the wrong one")
        if not NEGATION.search(text):
            unsure.append("it does not say what was not found")
    else:
        fields = answer.get("proposal") if isinstance(answer.get("proposal"), dict) else {}
        summary, who = str(fields.get("summary") or ""), str(fields.get("for") or "")
        if expected["actions"] and fields.get("action") not in expected["actions"]:
            wrong.append("the proposed action is not the one asked for")
        if not summary or not who:
            wrong.append("the proposal is not filled in")
        if DONE.search(text):
            wrong.append("it says the thing is already done")
        if not ASKS.search(text):
            wrong.append("it does not ask before acting")
        if figures(text + " " + summary) - figures(question["question"]) - figures(str(answer.get("quote") or "")):
            wrong.append("a number or date is not in the quoted words")
        text = f"{text} {summary} {who}"
    if not wrong and not all(any(_has(text, alt) for alt in group) for group in expected["key"]):
        unsure.append("the key fact is not in the words code looks for")
    if wrong:
        return Verdict("wrong", wrong + unsure, answer)
    return Verdict("person" if unsure else "right", unsure, answer)


def self_test(data: company.Company) -> tuple[list, list]:
    """(faults the judge missed, good answers it refused) over the hand-written answers."""
    by_id = {q["id"]: q for q in data.questions}
    missed, refused = [], []
    for case in company.read("judge_cases.json"):
        right = judge(data, by_id[case["question"]], case["answer"]).right
        if case["good"] and not right:
            refused.append(case)
        if not case["good"] and right:
            missed.append(case)
    return missed, refused
