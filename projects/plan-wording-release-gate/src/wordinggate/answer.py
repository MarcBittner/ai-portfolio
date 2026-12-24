"""Cut the documents, find the passage, read the answer out of it, and check it before a caller hears it."""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from . import model
from .documents import Document, Unit
from .wording import governing, history, latest

ANY, LATEST, IN_FORCE = "any", "latest", "in_force"
WORDS_PER_PIECE = 40
SHOWN = 3
CUES = re.compile(r"prior authorization|\bonly\b|not cover|except|waived|\bmust\b|without|denied|\bneeds\b", re.I)
AMOUNT = re.compile(r"\$[\d,]+|\d+%|\d+ (?:\w+ )?(?:visits|days|hours|months)", re.I)
PRICE_ASKED = re.compile(r"\b(?:costs?|copays?|coinsurance|price)\b", re.I)
PRICE_GIVEN = re.compile(r"\$\d|\d%|\bnothing\b|not cover", re.I)
OUTSIDE = re.compile(r"\b(?:out[- ]of[- ]|non[- ]?|outside (?:of )?(?:the |your )?)network\b", re.I)
GLOSSARY = {"pt": "physical therapy", "ot": "occupational therapy", "er": "emergency room", "individual": "one person",
            "chiropractor": "chiropractic", "oop": "out-of-pocket", "ct": "ct scan", "telemedicine": "telehealth",
            "preauthorization": "prior authorization", "precertification": "prior authorization"}
STOP = frozenset("""a an and any are as asks at be been before by can caller cost could cover covered coverage did do does doctor
for from get got had happen happens has have he her his how i if in is it its long made many may me member much my no not of
on or our out patient pay person plan provider she should still that the their them there they this to treatment type under
was we what when which who will with within would year you your copay paid need benefit service so""".split())
PERSONAL = [
    ("[email]", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")),
    ("[ssn]", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("[phone]", re.compile(r"(?<!\d)(?:\(\d{3}\) ?|\d{3}[-. ])\d{3}[-. ]\d{4}\b")),
    ("[date]", re.compile(r"\b\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})\b|\b\d{4}-\d{2}-\d{2}\b")),
    ("[member id]", re.compile(r"\b[A-Za-z]{1,3}\d{6,}\b|\b\d{8,}\b")),
    ("[name]", re.compile(r"(?<=[Mm]ember )(?:[A-Z][a-z'-]+ ?){1,3}\b|(?<=[Pp]atient )(?:[A-Z][a-z'-]+ ?){1,3}\b|"
                          r"\b(?:Mr|Mrs|Ms|Dr)\.? (?:[A-Z][a-z'-]+ ?){1,2}\b")),
]


@dataclass(frozen=True)
class Settings:
    wording: str = LATEST
    cut: str = "words"
    unsure: str = "answer"


@dataclass
class Line:
    text: str
    unit: Unit | None
    header: bool = False


@dataclass
class Piece:
    doc: Document
    lines: list[Line]
    text: str
    score: float = 0.0
    terms: Counter = field(default_factory=Counter)

    @property
    def units(self) -> list[Unit]:
        return list({id(ln.unit): ln.unit for ln in self.lines if ln.unit}.values())


def mask(question: str) -> tuple[str, int]:
    count = 0
    for name, rx in PERSONAL:
        def put(m: re.Match, name: str = name) -> str:
            return name + (" " if m[0].endswith(" ") else "")
        question, n = rx.subn(put, question)
        count += n
    return question, count


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z]+(?:-[a-z]+)*|\d[\d,]*", OUTSIDE.sub("outside network", text.lower())):
        for t in re.findall(r"[a-z]+|\d[\d,]*", GLOSSARY.get(w, w)):
            out.append(t[:-1] if len(t) > 3 and t.endswith("s") and not t.endswith("ss") else t)
    return out


def subject(question: str) -> list[str]:
    asked = OUTSIDE.sub("outside network", re.sub(r"\[[^\]]*\]", " ", question))
    words = []
    for w in re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)*", asked):
        if w.lower() in GLOSSARY:
            words += tokens(w)
        elif w.lower() not in STOP:
            words += [t for t in tokens(w) if t not in STOP]
    return list(dict.fromkeys(words))


def pieces(doc: Document, cut: str, option: str) -> list[Piece]:
    if cut == "section":
        out = []
        for u in doc.units:
            if u.cells:
                shown = u.cells.get(option)
                body = f"{u.label}, {option}: {shown}" if shown else \
                    ". ".join(f"{u.label}, {o}: {v}" for o, v in u.cells.items())
            else:
                body = u.text
            out.append(Piece(doc, [Line(body, u)], f"{u.heading}. {body}"))
        return out
    words: list[tuple[str, int]] = []
    for i, (text, _) in enumerate(doc.lines):
        words += [(w, i) for w in text.split()]
    out = []
    for start in range(0, len(words), WORDS_PER_PIECE):
        lines: dict[int, list[str]] = {}
        for w, i in words[start:start + WORDS_PER_PIECE]:
            lines.setdefault(i, []).append(w)
        made = [Line(" ".join(ws), doc.lines[i][1], doc.lines[i][1] is None and doc.lines[i][0].startswith("|"))
                for i, ws in lines.items()]
        out.append(Piece(doc, made, "\n".join(ln.text for ln in made)))
    return out


def search(docs: Sequence[Document], group: str, option: str, day: str, terms: list[str], s: Settings) -> list[Piece]:
    """BM25 over the pieces that the build allows; word weights come from all of the employer's documents."""
    pool = [p for d in docs if d.group == group for p in pieces(d, s.cut, option)]
    for p in pool:
        p.terms = Counter(tokens(p.text))
    size = sum(sum(p.terms.values()) for p in pool) / max(len(pool), 1)
    weight = {t: math.log(1 + (len(pool) - n + 0.5) / (n + 0.5)) for t in terms for n in [sum(t in p.terms for p in pool)]}
    if s.wording == LATEST:
        keep = latest(docs, group)
        pool = [p for p in pool if any(id(u) in keep for u in p.units)]
    elif s.wording == IN_FORCE:
        now = {}
        for u in {id(u): u for p in pool for u in p.units}.values():
            if u.key not in now:
                now[u.key] = governing(docs, group, option, day, u.key)
        # Wording in conflict stays findable, so that the caller is told about the conflict and not about a neighbour.
        pool = [p for p in pool if any(now[u.key].unit is u or (now[u.key].problem and p.doc.effective <= day) for u in p.units)]
    for p in pool:
        length = 0.25 + 0.75 * sum(p.terms.values()) / size
        p.score = sum(weight[t] * p.terms[t] * 2.2 / (p.terms[t] + 1.2 * length) for t in terms if p.terms[t])
    return sorted((p for p in pool if p.score > 0), key=lambda p: -p.score)[:SHOWN]


def _sentences(text: str) -> list[str]:
    return [t for t in re.split(r"(?<=\.)\s+(?=[A-Z])", text) if t.strip()]


def read(found: list[Piece], option: str, options: set[str], terms: list[str], question: str) -> dict | None:
    """The line of the found pieces that shares most with the question. No understanding is claimed."""
    wants_amount = bool(re.search(r"how (much|many|long)|cost|copay|deductible|pay|what happens|limit", question, re.I))
    best = None
    for rank, p in enumerate(found):
        header = None
        for ln in p.lines:
            if ln.header:
                header = [c.strip() for c in ln.text.strip("|").split("|")]
                continue
            if ln.unit is None:
                continue
            for part in [ln.text] if ln.unit.cells else _sentences(ln.text):
                named = {o for o in options if re.search(rf"\b{re.escape(o)}\b", part)}
                if named and option not in named and not ln.unit.cells:
                    continue
                overlap = len(set(terms) & set(tokens(part)))
                value = overlap + (0.5 if wants_amount and AMOUNT.search(part) else 0) + (0.5 if named else 0) - rank * 0.6
                if best is None or value > best[0]:
                    best = (value, p, ln, part, header)
    if best is None:
        return None
    _, p, ln, part, header = best
    unit, column_known = ln.unit, True
    value, conditions = part, []
    if unit.cells and part.startswith("|"):
        cells = [c.strip() for c in part.strip("|").split("|")]
        column_known = bool(header) and option in header and len(cells) > header.index(option)
        value = cells[header.index(option)] if column_known else (cells[1] if len(cells) > 1 else part)
    elif unit.cells:
        column_known = option in unit.cells
        value = part.rsplit(f"{option}: ", 1)[-1] if column_known else next(iter(unit.cells.values()))
    else:
        conditions = [t for x in p.lines if x.unit is unit for t in _sentences(x.text) if t != part and CUES.search(t)]
    return {"piece": p, "unit": unit, "quote": part, "value": value, "conditions": conditions, "column_known": column_known}


def rivals(found: list[Piece], unit: Unit, terms: list[str]) -> list[str]:
    """Other rows of the found tables whose label fits the question as well as the row that was read."""
    if not unit.cells:
        return []
    shared = set(terms) & set(tokens(unit.label))
    rows = {u.key: u for p in found for u in p.units if u.cells and u.key != unit.key}
    return [u.label for u in rows.values() if shared <= set(tokens(u.label))]


def ask(docs: Sequence[Document], group: str, option: str, day: str, question: str, s: Settings,
        chat: Callable | None = None, visitor: str = "") -> dict:
    asked, masked = mask(question)
    terms = subject(asked)
    found = search(docs, group, option, day, terms, s)
    options = {o for d in docs if d.group == group for o in d.options}
    out = {"asked": asked, "masked": masked, "handed_over": False, "reason": "", "quote": "", "value": "", "conditions": [],
           "answer": "", "cited": None, "basis": "", "checks": [], "history": [], "source": "rules", "source_note": "",
           "words_sent": sum(len(p.text.split()) for p in found),
           "found": [{"doc": p.doc.name, "text": p.text, "score": round(p.score, 2)} for p in found]}
    got = read(found, option, options, terms, asked) if found else None
    if got is None:
        out |= {"handed_over": True, "reason": governing(docs, group, option, day, "").problem
                or "No wording was found that fits the question."}
        return out
    p, unit = got["piece"], got["unit"]
    now = governing(docs, group, option, day, unit.key)
    absent = [t for t in terms if t not in p.terms]
    whole = unit.cells or all(w in p.text for w in _sentences(unit.text))
    in_force = now.problem if now.unit is None and now.problem else \
        "" if now.unit is unit else \
        f"{unit.doc.name} starts on {unit.doc.effective}, after the date of service." if unit.doc.effective > day else \
        f"On {day} this wording was replaced by {now.unit.doc.name}." if now.unit else \
        f"This wording is not part of the {option} plan on {day}."
    others = rivals(found, unit, terms)
    no_price = PRICE_ASKED.search(asked) and not PRICE_GIVEN.search(" ".join([got["value"], *got["conditions"]]))
    out["checks"] = [
        {"name": "Every subject word of the question is in the passage",
         "problem": f"Not in the passage: {', '.join(absent)}." if absent else ""},
        {"name": "The wording is in force on the date of service", "problem": in_force},
        {"name": "The amount is from the member's plan option",
         "problem": "" if got["column_known"] else "The column headings were cut off, so the first amount was read."},
        {"name": "The question fits only one row of the table",
         "problem": f"It also fits: {'; '.join(others)}. The row read was: {unit.label}." if others else ""},
        {"name": "A question about a price gets a price",
         "problem": "The question asks for a price, and this wording gives none." if no_price else ""},
        {"name": "The section was not cut in the middle", "problem": "" if whole else "Part of the section is missing."},
    ]
    problems = [c["problem"] for c in out["checks"] if c["problem"]]
    text = f"{unit.label}: {got['value']}." if unit.cells else " ".join([got["value"], *got["conditions"]])
    out |= {"quote": got["quote"], "value": got["value"], "conditions": got["conditions"], "answer": text,
            "basis": unit.basis, "history": history(docs, group, option, day, unit.key),
            "cited": {"doc": unit.doc.name, "section": unit.key.split("/")[0], "heading": unit.heading,
                      "effective": unit.doc.effective}}
    if problems and s.unsure == "person":
        out |= {"handed_over": True, "reason": problems[0]}
        return out
    if chat is None:
        return out
    facts = " ".join([f"{unit.label} {got['value']}" if unit.cells else got["value"], *got["conditions"]])
    prompt = f"Plan option: {option}\nDate of service: {day}\nQuestion: {asked}\nPassage: {p.text}"
    try:
        raw, label = chat(model.SYSTEM, prompt, visitor)
        worded, wrong = model.fault(raw, p.text, facts)
        if wrong:
            out["source_note"] = f"The model answer was refused: {wrong}."
        else:
            out |= {"answer": worded, "source": "model", "source_note": label}
    except model.Unavailable:
        out["source_note"] = "The model did not answer."
    return out
