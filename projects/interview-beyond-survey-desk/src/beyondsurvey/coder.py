"""Finds which reasons a respondent gave, and who brought each one up first."""
from __future__ import annotations

import re
from dataclasses import dataclass

RESPONDENT, INTERVIEWER = "respondent", "interviewer"
MAX_REASONS, MAX_PHRASES = 30, 60

YES = re.compile(r"^(oh |well |um |uh )*(yes|yeah|yep|yup|sure|definitely|absolutely|of course|i guess so|a bit|"
                 r"a little|that too|true|right)\b")
RULED_OUT = re.compile(
    r"\b(not (really )?(about|because of|worried about|bothered by|a question of)|wasn't|isn't|never felt|"
    r"no problem with|don't mind|nothing against|no issue with)( \S+){0,3} *$")
RULED_OUT_AFTER = re.compile(
    r"^( \S+){0,2} (wasn't|isn't|is not|was not|has nothing to do|had nothing to do|never bothered|doesn't bother)\b")
CLAUSE = re.compile(r"[.,;:!?]| but ")


class CodebookError(ValueError):
    pass


@dataclass(frozen=True)
class Reason:
    id: str
    label: str
    asked: bool
    phrases: tuple[str, ...]


@dataclass(frozen=True)
class Found:
    turn: int
    origin: str  # "own": the respondent said it first. "prompted": the interviewer did.
    quote: str
    named_at: int | None = None  # the interviewer's turn, None when it was an earlier conversation


def norm(text: str) -> str:
    return " ".join(text.replace("’", "'").replace("‘", "'").lower().split())


def parse_codebook(text: str) -> list[Reason]:
    out: list[Reason] = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) != 4:
            raise CodebookError(f"Codebook line {n}: write four parts with | between them: "
                                "short name | label | asked or not asked | phrases")
        rid, label, asked, phrases = parts
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", rid):
            raise CodebookError(f"Codebook line {n}: the short name may hold letters, digits, - and _ only")
        if asked.lower() not in ("asked", "not asked"):
            raise CodebookError(f"Codebook line {n}: the third part must be asked or not asked")
        if any(r.id == rid for r in out):
            raise CodebookError(f"Codebook line {n}: {rid} is there twice")
        words = tuple(dict.fromkeys(norm(p) for p in phrases.split(";") if p.strip()))
        if not words or any(len(re.sub(r"\W", "", w)) < 2 for w in words):
            raise CodebookError(f"Codebook line {n}: give at least one phrase, and two letters or more in each phrase")
        if len(words) > MAX_PHRASES or any(len(w) > 80 for w in words):
            raise CodebookError(f"Codebook line {n}: at most {MAX_PHRASES} phrases of 80 characters")
        out.append(Reason(rid, label[:80] or rid, asked.lower() == "asked", words))
    if not out:
        raise CodebookError("The codebook has no reason in it")
    if len(out) > MAX_REASONS:
        raise CodebookError(f"The codebook has more than {MAX_REASONS} reasons")
    return out


def unread(turns, found: dict[str, Found]) -> list[tuple[int, str]]:
    """Answers of five words or more in which no phrase was found."""
    # A bare "yes" to a named reason carries the start of the answer as its quote; the rest was not understood.
    known = {f.turn for f in found.values() if not YES.match(f.quote)}
    return [(n, text) for n, speaker, text in turns
            if speaker == RESPONDENT and n not in known and len(text.split()) >= 5]


def compile_book(book: list[Reason]) -> dict[str, re.Pattern]:
    def one(phrase: str) -> str:
        open_end = phrase.endswith("*")
        return re.escape(phrase.rstrip("*").strip()) + ("" if open_end else r"(?!\w)")
    return {r.id: re.compile(r"(?<!\w)(?:" + "|".join(one(p) for p in r.phrases) + ")") for r in book}


def said(text: str, pattern: re.Pattern) -> str | None:
    """The first phrase in the text that the speaker does not rule out in the same clause."""
    for m in pattern.finditer(text):
        before = CLAUSE.split(text[:m.start()])[-1]
        after = CLAUSE.split(text[m.end():])[0]
        if not RULED_OUT.search(before) and not RULED_OUT_AFTER.search(after):
            return m[0]
    return None


def read_interview(turns, book, named_before: set[str], patterns=None, changes=(),
                   said_before: set[str] | None = None) -> dict[str, Found]:
    """turns are (number, speaker, text) in order. named_before is what the interviewer had already named to
    this person in earlier conversations; it is extended with what is named here. changes are the reader's.
    said_before is what the person has raised unprompted so far: repeating it does not make the interviewer first."""
    removed = {c.reason for c in changes if c.action == "remove"}
    added = {c.reason: c.turn for c in changes if c.action == "add"}
    prompted = {c.reason for c in changes if c.action == "prompted"}
    patterns = patterns or compile_book(book)
    named: dict[str, int | None] = dict.fromkeys(named_before)
    found: dict[str, Found] = {}
    just_named: list[str] = []
    for number, speaker, raw in turns:
        text = norm(raw)
        if speaker == INTERVIEWER:
            just_named = [r for r, p in patterns.items() if p.search(text)]
            for r in just_named:
                named.setdefault(r, number)
            continue
        for r, p in patterns.items():
            if r in found or r in removed:
                continue
            quote = raw if added.get(r) == number else said(text, p)
            if quote is None and r in just_named and YES.match(text):
                quote = text[:60]
            if quote is not None:
                found[r] = Found(number, "prompted" if r in named or r in prompted else "own", quote, named.get(r))
        just_named = []
    said_before = set() if said_before is None else said_before
    said_before.update(r for r, f in found.items() if f.origin == "own")
    named_before.update(r for r in named if r not in said_before)
    return found
