"""Checks applied to the question before a model sees it, and to the answer before a person does."""

import json
import re

PERSONAL = re.compile(
    r"\bwho\b|which (people|person|customers|visitors)|\b(names?|phone|device|address(es)?|track|follow) |"
    r"where (do|does) (he|she|they personally)|individual|specific (person|customer|visitor)",
    re.IGNORECASE,
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def redact(text: str) -> str:
    return PHONE.sub("[phone removed]", EMAIL.sub("[email removed]", text))


def is_personal(question: str) -> bool:
    return bool(PERSONAL.search(question))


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
