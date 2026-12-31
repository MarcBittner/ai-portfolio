"""Find personal details, replace each with a numbered tag, and hold what is only doubtful."""

import re
from dataclasses import dataclass, field
from functools import lru_cache
from importlib.resources import files

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import PhoneRecognizer, SpacyRecognizer
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig, RecognizerResult

from .lists import (
    CAPITAL_WORDS,
    CLOSINGS,
    EXTRA_WORDS,
    LABEL_WORDS,
    NAME_WORDS,
    VERBS_AFTER_NAME,
)

LIMIT = 1000

_WORD = re.compile(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*")
_TITLE = r"(?:Mr|Mrs|Ms|Miss|Mx|Dr|mr|mrs|ms|miss|dr)\.?[ \t]+"
_CAP = r"[A-ZÀ-ÖØ-Þ][\w'’\-]*"
_MONTH = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December"
    r"|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\.?"
)
_DATE = (
    rf"\b(?:\d{{1,2}}[/.\-]\d{{1,2}}[/.\-]\d{{2,4}}|\d{{4}}-\d{{2}}-\d{{2}}"
    rf"|\d{{1,2}}(?:st|nd|rd|th)?[ \t]+{_MONTH},?[ \t]+\d{{4}}"
    rf"|{_MONTH}[ \t]+\d{{1,2}}(?:st|nd|rd|th)?,?[ \t]+\d{{4}})\b"
)
_BIRTH_CUE = re.compile(r"\b(born|birth|birthday|dob|d\.o\.b)\b", re.IGNORECASE)
_TAG_LIKE = re.compile(r"<([A-Z][A-Z ]*\d+)>")

KINDS = {
    "CHILD": "child",
    "ADULT": "adult",
    "BIRTH DATE": "birth date",
    "SCHOOL": "school",
    "EMAIL": "email",
    "PHONE": "phone",
    "ADDRESS": "address",
}


@lru_cache(maxsize=1)
def ordinary_words() -> frozenset[str]:
    text = files("mailmask").joinpath("data/words.txt").read_text(encoding="utf-8")
    return frozenset(text.split()) | EXTRA_WORDS


def _own_rules() -> list[PatternRecognizer]:
    def rule(entity: str, name: str, regex: str, flags: int = re.MULTILINE) -> PatternRecognizer:
        return PatternRecognizer(
            supported_entity=entity,
            name=name,
            patterns=[Pattern(name, regex, 0.9)],
            global_regex_flags=flags,
        )

    return [
        # Presidio's own email rule looks up domain suffixes online; this one needs no network.
        rule("EMAIL_ADDRESS", "email", r"\b[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+\b"),
        rule("PERSON", "name after a title", rf"(?<={_TITLE}){_CAP}(?:[ \t]+{_CAP})?"),
        rule(
            "PERSON",
            "name after student or child",
            rf"(?<=\b(?:student|pupil|child|son|daughter|named|called)[ \t]+){_CAP}(?:[ \t]+{_CAP})?",
        ),
        rule(
            "SCHOOL",
            "school",
            rf"(?:{_CAP}[ \t]+){{1,4}}(?:Elementary|Primary|Middle|High|Junior|Infant|Academy)"
            r"(?:[ \t]+School)?\b|(?:" + _CAP + r"[ \t]+){1,4}School\b",
        ),
        rule(
            "ADDRESS",
            "street address",
            rf"\b\d{{1,5}}[ \t]+(?:{_CAP}[ \t]+){{1,3}}"
            r"(?:Street|Road|Avenue|Lane|Drive|Court|Way|St|Rd|Ave)\b\.?",
        ),
        rule("DATE", "full date", _DATE, re.MULTILINE | re.IGNORECASE),
    ]


@lru_cache(maxsize=1)
def analyzer() -> AnalyzerEngine:
    nlp = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}],
            "ner_model_configuration": {
                "model_to_presidio_entity_mapping": {"PERSON": "PERSON"},
                "labels_to_ignore": [
                    "CARDINAL", "DATE", "EVENT", "FAC", "GPE", "LANGUAGE", "LAW", "LOC", "MONEY",
                    "NORP", "ORDINAL", "ORG", "PERCENT", "PRODUCT", "QUANTITY", "TIME", "WORK_OF_ART",
                ],
            },
        }
    ).create_engine()
    registry = RecognizerRegistry(supported_languages=["en"])
    for recognizer in [SpacyRecognizer(), PhoneRecognizer(), *_own_rules()]:
        registry.add_recognizer(recognizer)
    return AnalyzerEngine(registry=registry, nlp_engine=nlp, supported_languages=["en"])


@dataclass
class Span:
    start: int
    end: int
    kind: str
    tag: str = ""


@dataclass
class Checked:
    status: str
    text: str
    masked: str
    spans: list[Span] = field(default_factory=list)
    tags: dict[str, str] = field(default_factory=dict)
    doubts: list[dict] = field(default_factory=list)


def _norm(word: str) -> str:
    word = word.replace("’", "'").lower()
    return word[:-2] if word.endswith("'s") else word


def _trim_name(text: str, start: int, end: int) -> tuple[int, int] | None:
    """Cut greetings, possessives and plain words off the edges of a found name."""
    words = [(m.start() + start, m.end() + start, m.group()) for m in _WORD.finditer(text[start:end])]
    plain = CAPITAL_WORDS - {"may", "march"}

    def edge(word: str) -> bool:
        base = _norm(word)
        return base in plain or (word.islower() and base in ordinary_words() and base not in NAME_WORDS)

    while words and edge(words[0][2]):
        words.pop(0)
    while words and edge(words[-1][2]):
        words.pop()
    if not words:
        return None
    first, last = words[0][0], words[-1][1]
    if text[first:last].endswith(("'s", "’s")):
        last -= 2
    return first, last


def _signature_start(text: str) -> int:
    """Where the sign-off begins: names after it belong to adults."""
    offset = 0
    lines = text.split("\n")
    for index, line in enumerate(lines):
        words = [w.lower() for w in _WORD.findall(line)]
        if index and words and len(words) <= 3 and all(w in CLOSINGS for w in words):
            return offset + len(line)
        offset += len(line) + 1
    last = text.rstrip().rfind("\n")
    if last >= 0 and len(_WORD.findall(text[last:])) <= 2 and not re.search(r"[.!?]\s*$", text):
        return last
    closing = re.search(r"\b(?:Thanks|Thank you|Regards|Cheers|Best)[,!]?[ \t]+(?=[A-Z][\w'’\-]*\s*$)", text)
    return closing.end() if closing else len(text)


def _without_overlaps(text: str, found: list[Span]) -> list[Span]:
    kept: list[Span] = []
    for span in sorted(found, key=lambda s: (s.kind == "PERSON", -(s.end - s.start), s.start)):
        if all(span.end <= k.start or span.start >= k.end for k in kept):
            kept.append(span)
    kept.sort(key=lambda s: s.start)
    merged: list[Span] = []
    for span in kept:
        last = merged[-1] if merged else None
        both = last and last.kind == span.kind == "PERSON"
        if both and re.fullmatch(r"[ \t]+", text[last.end : span.start]):
            last.end = span.end
            continue
        merged.append(span)
    return merged


def _occurrences(text: str, word: str, any_case: bool) -> list[Span]:
    flags = re.IGNORECASE if any_case else 0
    pattern = rf"(?<![\w]){re.escape(word)}(?![\w])"
    return [Span(m.start(), m.end(), "PERSON") for m in re.finditer(pattern, text, flags)]


def _find(text: str, hide: set[str]) -> list[Span]:
    found: list[Span] = []
    results = analyzer().analyze(
        text,
        language="en",
        entities=["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "SCHOOL", "ADDRESS", "DATE"],
        score_threshold=0.4,
    )
    renamed = {"EMAIL_ADDRESS": "EMAIL", "PHONE_NUMBER": "PHONE"}
    for r in results:
        kind = renamed.get(r.entity_type, r.entity_type)
        if kind == "PERSON":
            trimmed = _trim_name(text, r.start, r.end)
            if trimmed:
                found.append(Span(*trimmed, kind))
        elif kind == "DATE":
            if _BIRTH_CUE.search(text[max(0, r.start - 30) : r.start]):
                found.append(Span(r.start, r.end, "BIRTH DATE"))
        else:
            found.append(Span(r.start, r.end, kind))

    names = [text[s.start : s.end] for s in found if s.kind == "PERSON"]
    for name in names:
        for word in _WORD.findall(name):
            word = re.sub(r"['’]s$", "", word)
            if len(word) > 1 and _norm(word) not in CAPITAL_WORDS - {"may", "march"}:
                found += _occurrences(text, word, any_case=_norm(word) not in ordinary_words())
    for word in hide:
        found += _occurrences(text, word, any_case=False)
    return _without_overlaps(text, found)


def _number(text: str, spans: list[Span]) -> dict[str, str]:
    """Give each span its tag. The same person keeps one number; first and full name count as one."""
    signature = _signature_start(text)
    people: list[dict] = []
    others: dict[tuple[str, str], str] = {}
    counts: dict[str, int] = {}
    tags: dict[str, str] = {}
    owner: dict[int, dict] = {}

    for i, span in enumerate(spans):
        if span.kind != "PERSON":
            continue
        value = text[span.start : span.end]
        words = {_norm(w) for w in _WORD.findall(value)}
        adult = bool(re.search(_TITLE + "$", text[: span.start])) or span.start >= signature
        person = next((p for p in people if words <= p["words"] or p["words"] <= words), None)
        if person is None:
            person = {"words": words, "adult": adult, "value": value}
            people.append(person)
        else:
            if len(words) > len(person["words"]):
                person["words"], person["value"] = words, value
            person["adult"] = person["adult"] or adult
        owner[i] = person

    for i, span in enumerate(spans):
        value = text[span.start : span.end]
        if span.kind == "PERSON":
            person = owner[i]
            span.kind = "ADULT" if person["adult"] else "CHILD"
            if "tag" not in person:
                counts[span.kind] = counts.get(span.kind, 0) + 1
                person["tag"] = f"<{span.kind} {counts[span.kind]}>"
            span.tag = person["tag"]
            tags[span.tag] = person["value"]
        else:
            key = (span.kind, value.lower())
            if key not in others:
                counts[span.kind] = counts.get(span.kind, 0) + 1
                others[key] = f"<{span.kind} {counts[span.kind]}>"
            span.tag = others[key]
            tags[span.tag] = value
    return tags


def _doubts(text: str, spans: list[Span], keep: set[str]) -> list[dict]:
    covered = [(s.start, s.end) for s in spans]

    def free(start: int, end: int) -> bool:
        return all(end <= a or start >= b for a, b in covered)

    def add(start: int, end: int, why: str) -> None:
        if text[start:end].endswith(("'s", "’s")):
            end -= 2
        if free(start, end) and text[start:end] not in keep:
            out.append({"word": text[start:end], "start": start, "end": end, "why": why})

    out: list[dict] = []
    words = ordinary_words()
    matches = list(_WORD.finditer(text))
    for index, m in enumerate(matches):
        word = m.group()
        base = _norm(word)
        if not free(m.start(), m.end()) or base in CAPITAL_WORDS - {"may", "march"}:
            continue
        before = text[: m.start()].rstrip(" \t\"'“‘(")
        sentence_start = not before or before[-1] in ".!?\n:;-"
        previous = _norm(matches[index - 1].group()) if index else ""
        following = _norm(matches[index + 1].group()) if index + 1 < len(matches) else ""
        if len(word) == 1:
            if word.isupper() and word not in "AI" and previous not in LABEL_WORDS:
                add(m.start(), m.end(), "a single capital letter can be an initial")
            continue
        known = base in words or ("-" in base and all(part in words for part in base.split("-")))
        if not known:
            add(m.start(), m.end(), "not an everyday English word")
        elif not word[0].isupper():
            continue
        elif base in NAME_WORDS:
            if not sentence_start or following in VERBS_AFTER_NAME:
                add(m.start(), m.end(), "an everyday word that is also a name")
        elif not sentence_start and not word.isupper():
            add(m.start(), m.end(), "a capital letter in the middle of a sentence")

    for m in re.finditer(r"\d(?:[ \-]?\d){5,}", text):
        add(m.start(), m.end(), "a long number can identify a pupil")
    for m in re.finditer(_DATE, text, re.IGNORECASE):
        add(m.start(), m.end(), "a full date can be a birth date")
    out.sort(key=lambda d: d["start"])
    return [d for i, d in enumerate(out) if i == 0 or d["start"] >= out[i - 1]["end"]]


def _replace(text: str, spans: list[Span]) -> str:
    """Presidio's anonymizer does the replacing; our numbering decides what goes in."""
    if not spans:
        return text
    operators, results = {}, []
    for i, span in enumerate(spans):
        entity = f"SPAN_{i}"
        operators[entity] = OperatorConfig("replace", {"new_value": span.tag})
        results.append(RecognizerResult(entity, span.start, span.end, 1.0))
    return AnonymizerEngine().anonymize(text=text, analyzer_results=results, operators=operators).text


def check(text: str, keep=(), hide=()) -> Checked:
    # A typed "<CHILD 1>" must not look like one of ours. Same length, so positions hold.
    text = _TAG_LIKE.sub(r"[\1]", text)
    spans = _find(text, set(hide))
    tags = _number(text, spans)
    doubts = _doubts(text, spans, set(keep))
    status = "held" if doubts else "ready"
    return Checked(status, text, _replace(text, spans), spans, tags, doubts)


def restore(reply: str, tags: dict[str, str]) -> str:
    return re.sub(r"<[A-Z][A-Z ]*\d+>", lambda m: tags.get(m.group(), m.group()), reply)
