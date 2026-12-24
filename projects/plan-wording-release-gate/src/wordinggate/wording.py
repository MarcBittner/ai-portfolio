"""Which wording of a section governs one plan option on one date of service."""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .documents import Document, Unit


@dataclass
class Governing:
    unit: Unit | None
    problem: str = ""
    deleted_by: Unit | None = None


def _applies(doc: Document, option: str) -> bool:
    return not doc.options or option in doc.options


def _find(doc: Document, key: str, option: str) -> Unit | None:
    # A table row that has no column for the option says nothing about it.
    # Deleting a whole section ends the rows of its table too.
    unit = doc.by_key.get(key)
    if unit is None and "/" in key:
        section = doc.by_key.get(key.split("/")[0])
        unit = section if section and section.deleted else None
    return unit if unit and (not unit.cells or option in unit.cells) else None


def base_document(docs: Sequence[Document], group: str, option: str, day: str) -> Document | None:
    plans = [d for d in docs if d.group == group and d.kind == "plan document" and d.effective <= day and _applies(d, option)]
    return max(plans, key=lambda d: (d.effective, d.adopted), default=None)


def governing(docs: Sequence[Document], group: str, option: str, day: str, key: str) -> Governing:
    base = base_document(docs, group, option, day)
    if base is None:
        return Governing(None, f"No plan document of {group} for {option} reaches back to {day}.")
    amendments = [d for d in docs if d.group == group and d.kind == "amendment" and d.effective <= day and _applies(d, option)]
    late = [u for d in amendments if d.effective < base.effective and d.adopted > base.adopted
            for u in [_find(d, key, option)] if u]
    if late:
        return Governing(None, f"{late[0].doc.name} was signed after {base.name} but starts before it. "
                               "The documents do not say which one counts now.")
    found = [u for d in [base, *(a for a in amendments if a.effective >= base.effective)]
             for u in [_find(d, key, option)] if u]
    if not found:
        return Governing(None)
    top = max(found, key=lambda u: (u.doc.effective, u.doc.adopted))
    for u in found:
        if u is top:
            continue
        twin = (u.doc.effective, u.doc.adopted) == (top.doc.effective, top.doc.adopted) and u.text != top.text
        if u.doc.adopted > top.doc.adopted or twin:
            return Governing(None, f"{u.doc.name} (signed {u.doc.adopted}, starts {u.doc.effective}) and {top.doc.name} "
                                   f"(signed {top.doc.adopted}, starts {top.doc.effective}) both change this wording, "
                                   "and the order of signing and starting disagrees.")
    if top.deleted:
        return Governing(None, f"{top.doc.name} deleted this section from {top.doc.effective}.", top)
    return Governing(top)


def latest(docs: Sequence[Document], group: str) -> set[int]:
    """The newest wording of each section, whatever the date of service or the option."""
    top: dict[str, Unit] = {}
    for d in docs:
        if d.group == group:
            for u in d.units:
                old = top.get(u.key)
                if old is None or (d.effective, d.adopted) >= (old.doc.effective, old.doc.adopted):
                    top[u.key] = u
    return {id(u) for u in top.values()}


def history(docs: Sequence[Document], group: str, option: str, day: str, key: str) -> list[dict]:
    now = governing(docs, group, option, day, key)
    out = []
    for d in sorted((d for d in docs if d.group == group), key=lambda d: (d.effective, d.adopted)):
        unit = d.by_key.get(key) or _find(d, key, option)
        if unit is None:
            continue
        if unit in (now.unit, now.deleted_by):
            state = "in force"
        elif d.effective > day:
            state = "not started"
        elif _find(d, key, option) is None or not _applies(d, option):
            state = "other option"
        else:
            state = "in conflict" if now.problem and not now.deleted_by else "replaced"
        out.append({"doc": d.name, "effective": d.effective, "adopted": d.adopted, "state": state,
                    "text": unit.cells.get(option) or unit.text, "heading": unit.label or unit.heading,
                    "section": key.split("/")[0]})
    return out
