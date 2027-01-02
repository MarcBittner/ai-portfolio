"""What code asks of a reading before it uses it: the words are in the paper, they say what is claimed,
they are about this case, and they stand in a place that can prove it."""

import re
from datetime import date

from . import schema

DELIVERY_WORDS = {"mail": r"\bmail\b", "email": r"\be-?mail\b", "courier": r"\bcourier\b", "hand": r"\bhand\b",
                  "clerk": r"\bclerk\b"}
WEEKS = {"one": 7, "two": 14, "three": 21, "four": 28}
SCHEDULE = ("trial", "expert_names", "discovery_close", "pretrial_lists")


def month_day(iso: str) -> str:
    day = date.fromisoformat(iso)
    return f"{day:%B} {day.day}"


def says_day(words: str, iso: str) -> bool:
    return re.search(rf"\b{month_day(iso)}\b", words) is not None


def weeks_named(words: str) -> int | None:
    found = re.search(r"\b(one|two|three|four) (more )?weeks?\b", words, re.IGNORECASE)
    return WEEKS[found.group(1).lower()] if found else None


def paragraph(text: str, words: str) -> str:
    at = text.find(words)
    start = text.rfind("\n\n", 0, at) + 1
    end = text.find("\n\n", at + len(words))
    return text[max(start, 0):end if end >= 0 else len(text)]


def certificate(text: str) -> str:
    at = text.find("CERTIFICATE OF SERVICE")
    return text[at:] if at >= 0 else ""


def found(item: dict, papers: dict) -> bool:
    paper = papers.get(item["paper"])
    return paper is not None and item["words"] in paper["text"]


def other_case(item: dict, papers: dict, case: str) -> bool:
    return any(n != case for n in re.findall(r"\d:\d{2}-cv-\d{5}", paragraph(papers[item["paper"]]["text"], item["words"])))


def read(answers: list[str], papers: dict) -> tuple[dict | None, int]:
    """The first answer that holds its schema and quotes only words that are there; at most one retry."""
    best = None
    for tries, text in enumerate(answers[:2], 1):
        facts = schema.parse(text)
        if facts is None:
            continue
        best = facts
        if all(found(item, papers) for item in facts["service"] + facts["dates"]):
            return facts, tries
    return best, min(len(answers), 2)


def service_fault(item: dict, papers: dict, case: str) -> str | None:
    if not found(item, papers):
        return "The quoted words are not in the paper."
    if other_case(item, papers, case):
        return "These words are about another case."
    paper = papers[item["paper"]]
    if paper["type"] != "requests" or item["words"] not in certificate(paper["text"]):
        return "Only the certificate of service can show the day of service."
    if item["day"] is None or not says_day(item["words"], item["day"]):
        return "The words do not give that day of service."
    return None


def delivery_of(item: dict) -> tuple[str | None, bool]:
    way = item["delivery"]
    if way and not re.search(DELIVERY_WORDS[way], item["words"], re.IGNORECASE):
        way = None
    consent = item["written_consent"] and re.search(r"\b(agreed|consent\w*) in writing\b", item["words"], re.IGNORECASE) is not None
    return way, consent


def date_fault(item: dict, papers: dict, case: str) -> str | None:
    """None when the item may change a date; otherwise the sentence that says why it changes nothing."""
    if not found(item, papers):
        return "The quoted words are not in the paper."
    if other_case(item, papers, case):
        return "These words are about another case."
    paper, event = papers[item["paper"]], item["event"]
    from_court = paper["type"] == "order" and paper["writer"] == "court"
    if event in SCHEDULE and not from_court:
        what = "the trial" if event == "trial" else "a date in the court's schedule"
        kind = "This email is no order." if paper["type"] == "email" else "This paper is no order."
        return f"Only the judge can move {what}. {kind}"
    if item["effect"] == "asks":
        return "Someone asked for more time. Asking changes nothing until the other side agrees."
    if item["effect"] == "talks":
        return "This is talk, not an order or an agreement."
    if item["effect"] == "agrees":
        if event != "admissions_answer" or paper["type"] != "email" or paper["writer"] != "other_lawyer":
            return "Only an email from the other lawyer can show that the other side agrees."
    elif not (from_court or (paper["type"] == "requests" and event == "admissions_answer")):
        return "This paper cannot set a date."
    if item["counting"] == "fixed":
        if item["day"] and not says_day(item["words"], item["day"]):
            return "The words do not give that day."
        if not item["day"] and item["effect"] != "agrees":
            return "No day is given."
    else:
        if item["days"] is None or not (re.search(rf"\b{item['days']}\b", item["words"]) or (
                item["effect"] == "agrees" and weeks_named(item["words"]) == item["days"])):
            return "The words do not give that number of days."
    return None
