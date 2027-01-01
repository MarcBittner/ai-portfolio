"""What the idea's free words state. Code checks every sentence; nothing here changes a decision."""
import json
import logging
import os
import re
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
RECORDED = HERE / "recorded_readings.json"
INSTRUCTION = (HERE / "reading_instruction.txt").read_text()

# fact -> (what the text mentions, form field, form values that contradict it, what the form says)
CHECKS = {
    "patient_identified": ("identified patients or members", "data", ("deid",), "de-identified data"),
    "diagnosis": ("a diagnosis", "data", (), ""),
    "acts_alone": ("that it acts by itself", "action", ("suggests",), "it only suggests"),
    "patient_reads": ("that patients or members receive it", "reader", ("staff", "system"),
                      "they do not read it"),
    "outside_vendor": ("an outside company", "vendor", ("inside",), "the data stays on our own systems"),
    "next_step_depends": ("that the next step depends on what is found", "work", ("fixed",),
                          "the steps are always the same"),
}
NO_PATIENT_DATA = ("staff", "business", "public")

WORDS = {
    "patient_identified": r"\b(patient|member)'?s?'? (name|number|id)\b|\bname and diagnos",
    "diagnosis": r"\bdiagnos\w*",
    "acts_alone": r"\bby itself\b|\bautomatically\b|\bwithout (a person|anyone|review)\b",
    "patient_reads": r"\b(to|message|email|text) (the |each )?(member|patient)s?\b",
    "outside_vendor": r"\bvendor'?s?\b|\boutside (company|tool|service)\b",
    "next_step_depends": r"\bdepending on\b|\bwhat (they|it) finds?\b",
}


def recorded(idea_id: str) -> list[dict]:
    entry = json.loads(RECORDED.read_text()).get(idea_id)
    return parse(entry["answer"]) if entry else []


def parse(answer: str) -> list[dict]:
    found = json.loads(re.sub(r"^```(json)?|```$", "", answer.strip()))["facts"]
    return [{"fact": str(f["fact"]), "sentence": str(f["sentence"])} for f in found]


def verified(facts: list[dict], text: str) -> list[dict]:
    return [f for f in facts if f["fact"] in CHECKS and f["sentence"].strip() and f["sentence"] in text]


def contradictions(facts: list[dict], form: dict) -> list[dict]:
    out = []
    for f in facts:
        mentions, field, clashing, says = CHECKS[f["fact"]]
        if f["fact"] in ("patient_identified", "diagnosis") and form["data"] in NO_PATIENT_DATA:
            says = "no patient data"
        elif form[field] not in clashing:
            continue
        out.append({"says": f"The text mentions {mentions}, but the idea was filed as: {says}.", "sentence": f["sentence"]})
    return out


def word_rules(text: str) -> list[dict]:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return [{"fact": fact, "sentence": s}
            for fact, pattern in WORDS.items()
            if (s := next((s for s in sentences if re.search(pattern, s, re.IGNORECASE)), None))]


def gateway(prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "user", "content": prompt}], "max_tokens": 600}).encode(),
        headers={"content-type": "application/json", "user-agent": "ai-idea-intake-board"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("model") or "language model"


def read(text: str, chat=gateway) -> dict:
    if not text.strip():
        return {"facts": [], "read_by": ""}
    if os.environ.get("LLM_GATEWAY_URL"):
        try:
            answer, label = chat(f"{INSTRUCTION}\n<idea>\n{text}\n</idea>\n")
            return {"facts": verified(parse(answer), text), "read_by": f"a model ({str(label)[:60]})"}
        except Exception:  # whatever the other side sends, the reader still gets an answer
            logging.getLogger(__name__).warning("model reading not used", exc_info=True)
    return {"facts": verified(word_rules(text), text), "read_by": "simple word rules"}
