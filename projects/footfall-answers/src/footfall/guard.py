"""Checks applied to the question before a model sees it, and to the answer before a person does."""

import json
import re

PERSONAL = re.compile(
    r"\bwho\b|which (people|person|customers|visitors)|\b(names?|phone|device|address(es)?|track|follow) |"
    r"where (do|does) (he|she|they personally)|individual|specific (person|customer|visitor)",
    re.IGNORECASE,
)
# One person, pointed at without a name: a pronoun, a word for one human, or "the customer who ...".
ONE_PERSON = re.compile(
    r"\b(he|she|him|her|his|hers|himself|herself|lady|woman|man|gentleman|guy|girl|boy|toddler|teenager|celebrity|"
    r"shoplifter|thief|stranger)\b|"
    r"\bmy (\w+ )?(wife|husband|partner|son|daughter|mother|mom|mum|father|dad|sister|brother|friend|boss|neighbou?r)\b|"
    r"\b(someone|somebody|anyone|anybody) (who|with|in|wearing|named|called)\b|"
    r"\b(a|an|the|that|this|one) (\w+ ){0,2}(person|shopper|customer|visitor|guest|couple|family|kid|child) "
    r"(who|that|with|in|wearing|from|at|named|called|came|come|went|was|is)\b",
    re.IGNORECASE,
)
FULL_NAME = re.compile(r"\b[A-Z][a-z]+ [A-Z][a-z]+\b")
NOT_A_NAME_WORDS = """
Did Does Do Is Are Was Were Has Have Had Can Could Will Would Should How What When Where Which Why Who Tell Show
Give Compare Find List And Or In On At For Of The Monday Tuesday Wednesday Thursday Friday Saturday Sunday
January February March April May June July August September October November December Black Cyber Christmas
Boxing New Year Easter Day Eve Area Store Shop Week Coffee Grocery Chain
"""
NOT_A_NAME = set(NOT_A_NAME_WORDS.split())
# Words an answer may repeat from the question although no lookup returned them.
TOPIC_WORDS = """
the and for are was were has have had did does not but with from this that these those than then they them their
there its our your you which what when where why how who all any each every both most least more less many much
few some store stores shop shops visit visits visited visitor visitors customer customers people traffic
footfall area areas week weeks weekly last past recent recently over during before after since against between
compared compare versus lost lose losing loss losses drop drops dropped fall fell falling down gain gained
gaining grew grow growing growth rise rose rising increase increased decrease decreased decline declined change
changed changes trend trends busy busier busiest quiet quietest peak hour hours time times day days daily
morning afternoon evening come comes coming draw draws doing going well best worst share percent average total
number about because reason reasons cause causes note notes local tell show give say know see can could would
should will may might been being get got like also only just into out per one two three four five six seven
eight nine ten first second same other others
"""
TOPIC = set(TOPIC_WORDS.split())
WORD = re.compile(r"[a-z]{3,}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def redact(text: str) -> str:
    return PHONE.sub("[phone removed]", EMAIL.sub("[email removed]", text))


def is_personal(question: str, places: list[str] | None = None) -> bool:
    for place in places or []:
        question = re.sub(re.escape(place), "it", question, flags=re.IGNORECASE)
    named = any(not set(m.group().split()) & NOT_A_NAME for m in FULL_NAME.finditer(_after_openers(question)))
    return bool(PERSONAL.search(question) or ONE_PERSON.search(question)) or named


def _after_openers(question: str) -> str:
    """The question without its first words that are not names, so "Did John Smith" leaves "John Smith"."""
    return " ".join(w for w in question.split() if w.strip(",.?!") not in NOT_A_NAME)


def beyond_the_data(answer: str, question: str, results: list[dict]) -> list[str]:
    """What the answer says about a person, or repeats from the question, that no lookup returned.

    A question can describe a person in words no list foresees. The data holds groups only, so a word that came
    from the question and is in neither the data nor the topic is a claim nothing supports.
    """
    person = ONE_PERSON.search(answer)
    known = TOPIC | set(WORD.findall(json.dumps(results).lower()))
    echoed = set(WORD.findall(answer.lower())) & set(WORD.findall(question.lower())) - known
    return sorted(echoed | ({person.group().lower()} if person else set()))


def numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in NUMBER.findall(text)}


def unsupported_numbers(answer: str, question: str, results: list[dict]) -> list[float]:
    """Numbers in the answer that no tool result (or the question) contains."""
    allowed = numbers(json.dumps(results)) | numbers(question)
    for result in results:
        for hour in result.get("hours", []):
            h = hour["hour"]
            allowed |= {float(h % 12 or 12), float(h + 1), float((h + 1) % 12 or 12)}
        if "weeks" in result:
            allowed.add(float(2 * result["weeks"]))
    allowed |= {0.0, float(len(results))}
    return sorted(n for n in numbers(answer) if n not in allowed)
