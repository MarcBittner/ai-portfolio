"""Acceptance criteria review: measurable or vague, categories covered, and the categories a story needs.

Everything here is plain rules on the story text; no model is consulted.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from .parser import Story

VAGUE = re.compile(
    r"\b(fast|quick|quickly|easy|easily|user-friendly|user friendly|intuitive|properly|correctly|as expected|reasonable|"
    r"appropriate|smooth|seamless|should work|works well|good|nice|simple)\b",
    re.I,
)
NEGATIVE = re.compile(
    r"\b(fail|failed|fails|failing|error|errors|invalid|reject|rejected|denied|deny|unauthori[sz]ed|forbidden|"
    r"not allowed|missing|timeout|timed out|unavailable|stop|stops|refus\w*|declin\w*|not disconnected|4\d\d|5\d\d)\b",
    re.I,
)
EDGE = re.compile(
    r"\b(edge|boundary|limit|limits|maximum|minimum|max|min|empty|zero|duplicate|duplicates|concurrent|twice|"
    r"three times|two failed|up to \d+|at most|at least|exactly once|large|expired|timeout)\b|\bwithin \d+\b",
    re.I,
)
PERMISSION = re.compile(
    r"\b(only|denied|deny|not allowed|unauthori[sz]ed|forbidden|cannot|restricted|permission denied|without permission)\b",
    re.I,
)
DATA = re.compile(
    r"\b(exactly once|record(?:ed|s|ing)?|ledger|audit|stored|persisted|saved|count|totals?|amount|currency|timestamp|"
    r"attribution|reconcil\w*|line items|report shows|appear\w*|logged)\b",
    re.I,
)
EXPECT_PERMISSION = re.compile(r"\b(admin|role|roles|permission|owner|manager|authori[sz]ed|restricted|scoped)\b", re.I)
EXPECT_DATA = re.compile(r"\b(ledger|record|payout|invoice|report|refund|attribution|audit|database|total|amount|reconcile)\b", re.I)

CATEGORIES = ("happy path", "edge cases", "negative path", "permission check", "data validation")


@dataclass
class CriterionCheck:
    text: str
    measurable: bool
    vague_terms: list[str] = field(default_factory=list)
    covers: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class StoryCheck:
    sid: str
    title: str
    state: str
    gaps: list[str]
    expected: list[str]
    criteria: list[CriterionCheck] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"sid": self.sid, "title": self.title, "state": self.state, "gaps": self.gaps,
                "expected": self.expected, "criteria": [c.as_dict() for c in self.criteria]}


def check_criterion(text: str) -> CriterionCheck:
    vague = sorted({m.group(0).lower() for m in VAGUE.finditer(text)})
    covers: list[str] = []
    if NEGATIVE.search(text):
        covers.append("negative path")
    if EDGE.search(text):
        covers.append("edge cases")
    if PERMISSION.search(text):
        covers.append("permission check")
    if DATA.search(text):
        covers.append("data validation")
    return CriterionCheck(text=text, measurable=not vague, vague_terms=vague, covers=covers)


def expected_categories(story: Story) -> list[str]:
    body = " ".join([story.title, *story.criteria])
    expected = ["happy path", "edge cases", "negative path"]
    if EXPECT_PERMISSION.search(body):
        expected.append("permission check")
    if EXPECT_DATA.search(body):
        expected.append("data validation")
    return [c for c in CATEGORIES if c in expected]


def analyze_story(story: Story) -> StoryCheck:
    checks = [check_criterion(c) for c in story.criteria]
    expected = expected_categories(story)
    covered = {"happy path"} if checks else set()
    for c in checks:
        covered.update(c.covers)
    gaps = [c for c in expected if c not in covered]
    if not checks:
        state = "missing"
    elif any(not c.measurable for c in checks):
        state = "vague"
    elif gaps:
        state = "partial"
    else:
        state = "complete"
    return StoryCheck(sid=story.sid, title=story.title, state=state, gaps=gaps, expected=expected, criteria=checks)
