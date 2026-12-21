"""Release scope text -> stories with acceptance criteria.

Plain structured text: a Release line, an optional Budget hours line, then story blocks separated by ---.
Each block has Story, Impact, Risk, Scope and a Criteria bullet list. Unknown lines are ignored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

LEVELS = ("high", "medium", "low")
SCOPES = ("new", "change", "fix")
LEVEL_ALIASES = {"med": "medium", "h": "high", "m": "medium", "l": "low"}
SCOPE_ALIASES = {"major": "new", "minor": "change", "bug": "fix"}


class ScopeError(ValueError):
    pass


@dataclass
class Story:
    sid: str
    title: str
    impact: str = "medium"
    risk: str = "medium"
    scope: str = "change"
    criteria: list[str] = field(default_factory=list)


@dataclass
class Release:
    name: str = "Untitled release"
    budget_hours: float | None = None
    stories: list[Story] = field(default_factory=list)


def _level(value: str, field_name: str) -> str:
    v = value.strip().lower()
    v = LEVEL_ALIASES.get(v, v)
    if v not in LEVELS:
        raise ScopeError(f"unknown {field_name}: {value!r} (use high, medium or low)")
    return v


def _scope(value: str) -> str:
    v = value.strip().lower()
    v = SCOPE_ALIASES.get(v, v)
    if v not in SCOPES:
        raise ScopeError(f"unknown scope: {value!r} (use new, change or fix)")
    return v


def _story_block(block: str, sid: str) -> Story | None:
    title = ""
    fields: dict[str, str] = {}
    criteria: list[str] = []
    in_criteria = False
    for raw in block.splitlines():
        line = raw.strip()
        if not line:
            continue
        if in_criteria and (line.startswith("-") or line.startswith("*")):
            item = line[1:].strip()
            if item and item.lower() not in ("none", "n/a", "tbd"):
                criteria.append(item)
            continue
        key, sep, value = line.partition(":")
        k = key.strip().lower()
        v = value.strip()
        if sep and k == "story":
            title = v
            in_criteria = False
        elif sep and k == "criteria":
            in_criteria = True
            if v and v.lower() not in ("none", "n/a", "tbd"):
                criteria.append(v)
        elif sep and k in ("impact", "risk", "scope"):
            fields[k] = v
            in_criteria = False
        elif in_criteria and line and not sep:
            criteria.append(line)
    if not title:
        if not any(fields) and not criteria:
            return None
        raise ScopeError(f"story block {sid} has no Story: line")
    return Story(
        sid=sid,
        title=title,
        impact=_level(fields.get("impact", "medium"), "impact"),
        risk=_level(fields.get("risk", "medium"), "risk"),
        scope=_scope(fields.get("scope", "change")),
        criteria=[c[:300] for c in criteria][:20],
    )


def parse_scope(text: str) -> Release:
    if not isinstance(text, str) or not text.strip():
        raise ScopeError("the release scope is empty")
    chunks = re.split(r"(?m)^\s*---+\s*$", text.strip())
    header = ""
    story_chunks = chunks
    if chunks and not re.search(r"(?m)^\s*story\s*:", chunks[0], re.I):
        header = chunks[0]
        story_chunks = chunks[1:]
    rel = Release()
    for raw in header.splitlines():
        key, sep, value = raw.strip().partition(":")
        if not sep:
            continue
        k = key.strip().lower()
        v = value.strip()
        if k == "release" and v:
            rel.name = v[:120]
        elif k in ("budget hours", "budget", "test hours") and v:
            try:
                rel.budget_hours = float(v)
            except ValueError as exc:
                raise ScopeError(f"budget hours is not a number: {value!r}") from exc
            if rel.budget_hours <= 0 or rel.budget_hours > 80:
                raise ScopeError("budget hours must be between 0 and 80")
    for i, chunk in enumerate(story_chunks, 1):
        st = _story_block(chunk, f"S{i}")
        if st is not None:
            st.sid = f"S{len(rel.stories) + 1}"
            rel.stories.append(st)
    if not rel.stories:
        raise ScopeError("no stories found (each story block starts with Story:)")
    if len(rel.stories) > 30:
        raise ScopeError("at most 30 stories per scope")
    return rel
