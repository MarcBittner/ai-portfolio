"""Check every guide against the live version and decide what may be published."""

from __future__ import annotations

import difflib
import hashlib
import re
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

from . import business, facts
from .claims import CRITICAL, Checker, Claim, Context, Sentence, Version, limit, money, say
from .facts import Fact, norm

ALLOWED_DAYS = 5


class SolutionMismatch(ValueError):
    pass


def digest(*parts: str) -> str:
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:16]


# --- the text of a guide --------------------------------------------------------------------

MARK = re.compile(r"^(\s*)(#{1,6}\s+|\d+[.)]\s+|[-*•]\s+)?")
NOT_AN_END = re.compile(r"(?:\b(?:e\.g|i\.e|U\.S|No|vs|etc|Jan|Feb|Aug|Sept|Oct|Nov|Dec|Mr|Ms|Dr)"
                        r"|\b[A-Z])\.$")


@dataclass
class Block:
    kind: str  # heading step bullet text
    level: int
    marker: str
    start: int
    end: int
    sentences: list[Sentence]


def blocks_of(text: str) -> list[Block]:
    out, at = [], 0
    context = Context()
    for line in text.split("\n"):
        start, at = at, at + len(line) + 1
        if not line.strip() or re.fullmatch(r"[\s|:-]+", line):
            continue
        m = MARK.match(line)
        marker = (m.group(2) or "").strip()
        kind = ("heading" if marker.startswith("#") else "step" if marker[:1].isdigit()
                else "bullet" if marker else "text")
        body = start + m.end()
        end = start + len(line.rstrip())
        if kind == "heading":
            context = Context(text[body:end])
        sentences, a = [], body
        for stop in re.finditer(r"[.!?][\"\u201d*)]*\s+(?=[\"\u201c*(]*[A-Z0-9])", text[body:end]):
            b = body + stop.end()
            piece = text[a:b].rstrip()
            if NOT_AN_END.search(piece):
                continue
            sentences.append(Sentence(piece, a, a + len(piece), context))
            a = b
        if a < end:
            sentences.append(Sentence(text[a:end], a, end, context))
        out.append(Block(kind, len(marker) if kind == "heading" else 0, marker, start,
                         end, sentences))
    return out


def insert_after(text: str, block: Block, sentence: str) -> str:
    """Add a step below a block and renumber the steps that follow it."""
    lines = text.split("\n")
    row = text.count("\n", 0, block.start)
    if block.kind != "step":
        prefix = "- " if block.kind == "bullet" else ""
        return "\n".join(lines[: row + 1] + [prefix + sentence] + lines[row + 1:])
    m = re.match(r"^(\s*)(\d+)([.)]\s+)", lines[row])
    lines.insert(row + 1, f"{m.group(1)}{int(m.group(2)) + 1}{m.group(3)}{sentence}")
    for i in range(row + 2, len(lines)):
        n = re.match(r"^(\s*)(\d+)([.)]\s+)(.*)$", lines[i])
        if not n or int(n.group(2)) == 1:
            break
        lines[i] = f"{n.group(1)}{int(n.group(2)) + 1}{n.group(3)}{n.group(4)}"
    return "\n".join(lines)


# --- what shipped ---------------------------------------------------------------------------


def _title(fact: Fact, old: Fact | None, new: Fact | None, checker: Checker) -> tuple[str, str]:
    """A headline and a full sentence for the release note."""
    kind, where = fact.kind, fact.where
    if kind == "privilege":
        role, table = f"{fact.name}s", f"{fact.extra['table']}s"
        verb = {"Read": "view", "Write": "edit"}.get(fact.extra["verb"], fact.extra["verb"].lower())
        if old and new:
            reach = {"Basic": "their own", "Global": "all"}
            a, b = (reach.get(f.value, "their business unit's") for f in (old, new))
            return (f"{role} can now {verb} {b} {table}",
                    f"{role} can now {verb} {b} {table}. Before, they could {verb} {a}.")
        head = f"{role} can {'now' if new else 'no longer'} {verb} {table}"
        return head, head + "."
    if kind == "role":
        return (f"{'New' if new else 'Removed'} role: {fact.name}",) * 2
    if kind == "threshold":
        if old and new and old.value[1] == new.value[1]:
            word = "includes" if new.value[0] in ("gte", "lt") else "leaves out"
            head = f"{fact.name} now {word} exactly {money(new.value[1])}"
            return head, f"{head}. It was {limit(old.value)}. It is now {limit(new.value)}."
        if old and new:
            head = f"{fact.name} is now {limit(new.value)}"
            return head, f"{head}. It was {limit(old.value)}."
        return ((f"New limit: {fact.name}, {limit(new.value)}" if new else
                 f"{fact.name} of {limit(old.value)} is gone"),) * 2
    if kind == "duration":
        if old and new:
            head = f"{fact.name} is now {say(new)}"
            return head, f"{head}. It was {say(old)}."
        return ((f"New time limit: {fact.name}, {say(new)}" if new else
                 f"{fact.name} of {say(old)} is gone"),) * 2
    if kind == "approver":
        if old and new:
            return (f"{new.value} replaces {old.value}",
                    f"The {new.value} takes over from the {old.value} "
                    f"in the {fact.flow} flow.")
        return ((f"New approver: {new.value}" if new else
                 f"{old.value} no longer approves"),) * 2
    if kind == "required":
        word = "required" if fact.value else "optional"
        return (f"{fact.name} is now {word}",
                f"The **{fact.name}** field on the {where} is now {word}.")
    if kind == "text" and old and new:
        return (f"Text on the {where} changed",
                f"The {where} now says: {str(new.value).rstrip('.')}.")
    if old and new:
        noun = {"button": "button", "field": "field", "option": "option",
                "screen": "screen"}.get(kind, "text")
        return (f"{old.value} is now {new.value}",
                f"The **{old.value}** {noun} on the {where} is now **{new.value}**.")
    if new:
        need = checker.history.get(fact.id.rsplit("|", 1)[0] + "|required", [None])[-1]
        extra = "required " if kind == "field" and need and need.value else ""
        noun = "text on screen" if kind == "text" else kind
        return (f"New {extra}{noun}: {fact.value}",
                f"There is a new {extra}{noun}, **{fact.value}**"
                + ("." if kind == "screen" else f", on the {where}."))
    return (f"{fact.value} is gone",
            f"**{fact.value}** is no longer on the {where}." if kind != "screen"
            else f"The **{fact.value}** screen is gone.")


def _excerpt(version: Version, path: str, line: int) -> dict | None:
    text = version.snap.files.get(path)
    if text is None or not line:
        return None
    lines = text.split("\n")
    lo = max(line - 3, 0)
    near = lines[lo: line + 2]
    margin = min((len(x) - len(x.lstrip()) for x in near if x.strip()), default=0)
    return {"version": version.label, "path": path, "line": line, "from": lo + 1,
            "lines": [x[margin: margin + 220] for x in near]}


def _announced(notices: str, old: Fact | None, new: Fact | None) -> bool:
    text = re.sub(r"\s+", " ", notices).casefold()
    for f in (old, new):
        if not f:
            continue
        if f.kind == "privilege":
            if f.name.casefold() in text and f.extra["verb"].casefold() in text:
                return True
        elif f.kind == "text" and old and new:
            fresh = set(str(new.value).casefold().split()) - set(str(old.value).casefold().split())
            if any(re.search(r"\d", w) and w in text for w in fresh):
                return True
        elif f.kind == "required":
            if f.name.casefold() in text:
                return True
        else:
            said = (money(f.value[1]) if f.kind == "threshold" else say(f)).casefold()
            if re.search(rf"(?<!\w){re.escape(said)}(?!\w)", text):
                return True
    return False


GROUP = {"threshold": "Approvals", "duration": "Approvals", "approver": "Approvals",
         "privilege": "Access", "role": "Access"}


def _changes(checker: Checker, notices: list[str]) -> list[dict]:
    versions = checker.versions
    out = []
    for fid, line in checker.history.items():
        facts.tick()
        i = next((i for i in range(len(line) - 1, 0, -1)
                  if (line[i] is None) != (line[i - 1] is None)
                  or (line[i] and line[i].value != line[i - 1].value)), None)
        old, new = line[0], line[-1]
        same = (old is None) == (new is None) and (not old or old.value == new.value)
        if i is None or same:
            continue
        fact = new or old
        label = checker.history.get(fid.rsplit("|", 1)[0] + "|label", [])
        if fact.kind == "required" and label and not (label[0] and label[-1]):
            continue  # said together with the field that came or went
        if fact.kind != "role" and fid.startswith("role:"):
            role = checker.history[fid.split("|")[0]]
            if not (role[0] and role[-1]):
                continue
        title, sentence = _title(fact, old, new, checker)
        out.append({
            "id": fid, "kind": fact.kind, "group": GROUP.get(fact.kind, "Screens and fields"),
            "title": title, "sentence": sentence.rstrip(".") + ".", "since": versions[i].label,
            "announced": _announced("\n".join(notices), old, new),
            "held": fid in checker.conflicts and fid not in checker.rulings,
            "before": _excerpt(versions[0], old.path, old.line) if old else None,
            "after": _excerpt(versions[-1], new.path, new.line) if new else None,
        })
    return out


def _formula_changes(checker: Checker, notices: list[str]) -> tuple[list[dict], list[str]]:
    """Changes the tool can see but not turn into a statement, and pure layout."""
    versions = checker.versions
    first, live = versions[0].snap, versions[-1].snap
    new_ids = {f.id.rsplit("|", 1)[0] for f in live.facts.values()
               if f.id not in first.facts and f.kind in ("field", "button", "approver", "screen")}
    grouped: dict[str, dict] = {}
    for key in first.behaviour.keys() | live.behaviour.keys():
        facts.tick()
        a, b = first.behaviour.get(key), live.behaviour.get(key)
        if a and b and a[1] == b[1]:
            continue
        entry = b or a
        owner = key.rsplit("|", 1)[0]
        screen = "|".join(key.split("|")[:2])
        if screen in checker.history and not all(
                (checker.history[screen][0], checker.history[screen][-1])):
            continue  # the whole screen came or went
        if (not a and owner in new_ids) or f"{owner}|label" in checker.history and not (a and b):
            continue
        # A nameless control inside a new, named one is part of it.
        if not (a and b) and entry[0] != entry[5] and any(
                f.name == entry[0] and f.screen == entry[4] and not all(
                    (checker.history[f.id][0], checker.history[f.id][-1]))
                for line in checker.history.values() for f in line if f and f.kind == "field"):
            continue
        if not (a and b) and any(k.startswith(owner + "|") for k in checker.history):
            continue
        i = next(i for i in range(len(versions) - 1, 0, -1)
                 if (versions[i].snap.behaviour.get(key) or (0, 0))[1]
                 != (versions[i - 1].snap.behaviour.get(key) or (0, 0))[1])
        name = entry[5] if key.startswith("app:") else entry[0]
        verb = "works differently" if a and b else "is new" if b else "is gone"
        if owner in grouped and a and b:
            grouped[owner]["props"].append(key.rsplit("|", 1)[1])
            continue
        if owner in grouped:
            continue
        grouped[owner] = {
            "id": key, "kind": "formula", "group": "Read these yourself",
            "title": f"{name} {verb}", "place": entry[4], "props": [key.rsplit("|", 1)[1]],
            "sentence": "", "since": versions[i].label,
            "announced": name.casefold() in "\n".join(notices).casefold(), "held": False,
            "before": _excerpt(versions[0], a[2], a[3]) if a else None,
            "after": _excerpt(versions[-1], b[2], b[3]) if b else None,
        }
    # A control that came or went brings its layout along; only a move is worth a line.
    ignored = sorted(f"{b[4]}, {b[5]}: {k.rsplit('|', 1)[1]}" for k, b in live.layout.items()
                     if k in first.layout and first.layout[k][1] != b[1])
    return sorted(grouped.values(), key=lambda c: c["id"]), ignored


# --- one guide ------------------------------------------------------------------------------


def _claim_out(c: Claim, checker: Checker) -> dict:
    line = checker.history.get(c.fact_id) or [None]
    first = next((v for v in zip(checker.versions, line, strict=False) if v[1]), None)
    if c.since and first:  # show the last version in which the sentence was still true
        i = next((i for i, v in enumerate(checker.versions) if v.label == c.since), 0)
        first = next(((v, f) for v, f in reversed(list(zip(checker.versions[:i], line[:i],
                     strict=False))) if f), first)
    now = line[-1]
    before = _excerpt(first[0], first[1].path, first[1].line) if first else None
    after = _excerpt(checker.versions[-1], now.path, now.line) if now else None
    return {"kind": c.kind, "verdict": c.verdict, "text": c.text, "reason": c.reason,
            "since": c.since, "fact_id": c.fact_id,
            "before": before if c.verdict != "ok" else None, "after": after}


WORST = ["hold", "false", "check", "ok"]


def _document(doc: dict, state: dict, checker: Checker, changes: list[dict],
              formulas: list[dict], live_hash: str) -> dict:
    signoffs, versions = state.get("signoffs") or {}, state["versions"]
    dates = {v["label"]: date.fromisoformat(v["approved_on"]) for v in versions}
    text = doc["text"]
    blocks = blocks_of(text)
    out_blocks, tally, clocks = [], {"ok": 0, "signed": 0, "false": 0, "hold": 0, "check": 0}, []
    critical, stale = [], []
    seen_facts: dict[str, int] = {}  # fact id -> index of the last block that states it
    screens = {checker.screens[n] for b in blocks if b.kind == "heading"
               for n in checker.screens if n in norm(b.sentences[0].text if b.sentences else "")}
    here = ""
    for i, block in enumerate(blocks):
        if block.kind == "heading":
            head = norm(text[block.start:block.end])
            here = next((checker.screens[n] for n in sorted(checker.screens, key=len, reverse=True)
                         if re.search(rf"\b{re.escape(n)}\b", head)), "")
        rows = []
        for s in block.sentences:
            s.context = Context(s.context.heading, here)
            claims, after = checker.check(s)
            here = after
            verdict = min((c.verdict for c in claims), key=WORST.index, default="none")
            key = digest(s.text, live_hash)
            if verdict in ("false", "check") and signoffs.get(key):
                verdict = "signed"
            if verdict != "none":
                tally[verdict] += 1
            for c in claims:
                if c.fact_id:
                    seen_facts[c.fact_id] = i
                if verdict in ("false", "hold") and c.since:
                    clocks.append(c.since)
            if verdict == "false":
                bad = {c.kind for c in claims if c.verdict == "false"}
                (critical if bad & CRITICAL else stale).append(s.text)
            rows.append({
                "text": s.text, "start": s.start, "end": s.end, "key": key, "verdict": verdict,
                "claims": [_claim_out(c, checker) for c in claims],
                "suggestion": checker.suggest(s, claims) if verdict == "false" else None,
                "note": signoffs.get(key),
            })
        out_blocks.append({"kind": block.kind, "level": block.level, "marker": block.marker,
                           "sentences": rows})

    gaps = _gaps(text, blocks, seen_facts, screens, checker, changes, formulas)
    for g in gaps:
        g["key"] = digest(doc["id"], g["id"], live_hash)
        g["note"] = signoffs.get(g["key"])
        if g["blocks"] and not g["note"]:
            clocks.append(g["since"])
    open_gaps = [g for g in gaps if g["blocks"] and not g["note"]]

    total = sum(tally.values())
    right = tally["ok"] + tally["signed"]
    share = Fraction(right, total) if total else None
    standard = Fraction(str(state.get("standard", 95)))
    blockers = []

    def block_if(items, kind, one, many):
        if items:
            n = items if isinstance(items, int) else len(items)
            blockers.append({"kind": kind, "text": f"{n} {one if n == 1 else many}"})

    serious = "amount, time limit, approver, permission or required field"
    block_if(critical, "critical", f"sentence states a wrong {serious}",
             f"sentences state a wrong {serious}")
    block_if(tally["hold"], "hold", "sentence waits for the developer's answer",
             "sentences wait for the developer's answer")
    block_if(tally["check"], "check", "sentence needs a look in the live app",
             "sentences need a look in the live app")
    block_if(open_gaps, "gap", "change is missing from this guide",
             "changes are missing from this guide")
    if share is None:
        blockers.append({"kind": "empty", "text": "No sentence here could be tested. Put button "
                         "and field names in bold or in quotation marks."})
    elif share * 100 < standard:
        blockers.append({"kind": "accuracy", "text": f"{_percent(share)} percent accurate, below "
                         f"the {float(standard):g} percent standard"})

    approval = (state.get("approvals") or {}).get(doc["id"])
    text_hash = digest(text)
    if blockers:
        status = "reopened" if approval else "work"
    elif approval and approval["text_hash"] == text_hash:
        status = "approved"
    elif not stale and not gaps and text == doc.get("original", text) and not approval:
        status = "current"
    else:
        status = "ready"
    deadlines = {c: business.add_business_days(dates[c], ALLOWED_DAYS) for c in clocks}
    due = min(deadlines.values(), default=None) if status not in ("approved", "current") else None
    today = date.fromisoformat(state["as_of"])
    return {
        "id": doc["id"], "title": doc["title"], "blocks": out_blocks, "gaps": gaps,
        "tally": tally, "total": total,
        "accuracy": _percent(share) if share is not None else None,
        "blockers": blockers, "stale": stale, "status": status, "text_hash": text_hash,
        "approved_version": approval["version"] if approval else None,
        "due": due.isoformat() if due else None,
        "days_left": business.days_left(today, due) if due else None,
    }


def _percent(share: Fraction) -> float:
    return int(share * 1000) / 10  # rounded down, so 94.99 never reads as 95


def _gaps(text, blocks, seen: dict[str, int], headed: set[str], checker: Checker,
          changes: list[dict], formulas: list[dict]) -> list[dict]:
    """Changes this guide should mention and does not."""
    counts: dict[str, int] = {}
    flows: dict[str, int] = {}
    for fid in seen:
        f = checker.last(fid) if fid in checker.history else None
        if f and f.kind in ("button", "field"):
            counts[f.screen] = counts.get(f.screen, 0) + 1
        if f and f.kind == "approver":
            flows[f.flow] = flows.get(f.flow, 0) + 1
    size: dict[str, int] = {}
    for f in checker.versions[0].snap.facts.values():
        if f.kind in ("button", "field"):
            size[f.screen] = size.get(f.screen, 0) + 1
    # A guide documents a screen when a heading names it or it names half of what is on it.
    covers = headed | {s for s, n in counts.items() if n >= 2 and 2 * n >= size.get(s, 0)}
    flat = norm(text)
    out = []
    for c in changes:
        now = checker.history[c["id"]][-1]
        if c["before"] is None and now and c["kind"] in ("field", "button"):
            if now.screen not in covers or norm(str(now.value)) in flat:
                continue
            need = checker.history.get(c["id"].rsplit("|", 1)[0] + "|required", [None])[-1]
            must = bool(need and need.value)
            sentence = (f"Complete **{now.value}**." + (" This field is required." if must else "")
                        if c["kind"] == "field" else f"Select **{now.value}**.")
            result = None
            if c["kind"] == "field":
                before = [(checker.last(f).order, i) for f, i in seen.items()
                          if (k := checker.history[f][-1]) and k.screen == now.screen
                          and k.kind in ("field", "button") and k.order < now.order]
                if before:
                    result = insert_after(text, blocks[max(before)[1]], sentence)
            out.append({**c, "blocks": must, "suggestion": sentence if result else None,
                        "result_text": result,
                        "why": f"This guide walks through the {now.where} and does not mention "
                               "it."})
        elif c["before"] is None and now and c["kind"] == "approver":
            if flows.get(now.flow, 0) >= 2 and norm(str(now.value)) not in flat:
                out.append({**c, "blocks": True, "suggestion": None, "result_text": None,
                            "why": "This guide lists the approvers of this flow and leaves one "
                                   "out. Add it to the sentence it belongs with."})
        elif c["kind"] == "required" and now and now.value:
            label = c["id"].rsplit("|", 1)[0] + "|label"
            if label in seen and c["id"] not in seen:
                out.append({**c, "blocks": False, "suggestion": None, "result_text": None,
                            "why": "The guide names this field without saying it is required."})
    for c in formulas:
        if c["place"] in covers or flows.get(c["place"], 0) >= 2:
            out.append({**c, "blocks": True, "suggestion": None, "result_text": None,
                        "why": f"This guide describes {c['place']}. The tool cannot read what a "
                               "formula means. Compare the two versions, correct the guide if "
                               "needed, then record what you saw."})
    return out


# --- everything -----------------------------------------------------------------------------


def build_checker(state: dict) -> tuple[Checker, list[str]]:
    versions, notices = [], []
    for v in state["versions"]:
        snap = facts.read(v["files"])
        if versions:
            old = versions[-1].snap
            ids = set(old.facts) | set(old.behaviour)
            if not ids & (set(snap.facts) | set(snap.behaviour)):
                raise SolutionMismatch(
                    f"{v['label']} shares no screen, flow or role with {versions[-1].label}. "
                    "These look like two different solutions.")
            for part in facts.carry_over(old, snap):
                notices.append(f"The files of {v['label']} hold no {part}. They are taken as "
                               f"unchanged since {versions[-1].label}, not as deleted.")
            facts.align(old, snap)
        elif not snap.facts:
            raise SolutionMismatch(f"{v['label']} holds nothing a guide could describe.")
        versions.append(Version(v["label"], snap))
    return Checker(versions, state.get("rulings") or []), notices


def analyse(state: dict) -> dict:
    facts.start_clock()
    checker, notices = build_checker(state)
    versions = state["versions"]
    told = [v.get("notice") or "" for v in versions[1:]]
    changes = _changes(checker, told)
    formulas, ignored = _formula_changes(checker, told)
    live = versions[-1]
    live_hash = digest(*(f"{p}\0{t}" for p, t in sorted(live["files"].items())))
    documents = [_document(d, state, checker, changes, formulas, live_hash)
                 for d in state["documents"]]
    for c in changes + formulas:
        c["sentences"] = sum(1 for d in documents for b in d["blocks"] for s in b["sentences"]
                             if s["verdict"] in ("false", "hold", "signed")
                             and any(k["fact_id"] == c["id"] for k in s["claims"]))
        c["missing_in"] = [d["title"] for d in documents
                           for g in d["gaps"] if g["id"] == c["id"]]
    conflicts = []
    for fid, k in checker.conflicts.items():
        seen, runs = k["screen_fact"], k["flow_fact"]
        conflicts.append({
            "fact_id": fid, "ruled": fid in checker.rulings,
            "title": f"{runs.name}: the screen and the flow disagree",
            "question": f"In {live['label']} the {seen.where} tells people \"{seen.value}\" "
                        f"The {runs.where}, uses {say(runs)}. Which one is right, and when "
                        "will the other be corrected?",
            "screen": _excerpt(checker.versions[-1], seen.path, seen.line),
            "flow": _excerpt(checker.versions[-1], runs.path, runs.line),
        })
    clocks = []
    for v in versions[1:]:
        start = date.fromisoformat(v["approved_on"])
        due = business.add_business_days(start, ALLOWED_DAYS)
        clocks.append({"label": v["label"], "approved_on": v["approved_on"],
                       "due": due.isoformat(), "skipped": business.skipped(start, due)})
    return {"documents": documents, "changes": changes + formulas, "ignored": ignored,
            "conflicts": conflicts, "notices": notices, "clocks": clocks,
            "live": live["label"], "first": versions[0]["label"]}


def release_note(state: dict, result: dict) -> str:
    """The change log for staff. Anything still disputed is named, not stated."""
    live, first = result["live"], result["first"]
    lines = [f"# Release {live}: what changed since {first}", ""]
    open_docs = [d for d in result["documents"] if d["status"] in ("work", "reopened", "ready")]
    if open_docs:
        n = len(open_docs)
        lines += [f"DRAFT. {n} {'guide is' if n == 1 else 'guides are'} not approved yet.", ""]
    for group in ("Screens and fields", "Approvals", "Access"):
        mine = [c for c in result["changes"] if c["group"] == group]
        if mine:
            lines += [f"## {group}", ""]
            for c in mine:
                lines.append(f"- {c['title'].split(' is now ')[0]}: on hold until the developer "
                             "confirms the value." if c["held"] else f"- {c['sentence']}")
            lines.append("")
    signed = [(c, n) for c in result["changes"] if c["kind"] == "formula"
              for n in [next((g["note"] for d in result["documents"] for g in d["gaps"]
                              if g["id"] == c["id"] and g["note"]), None)]]
    if signed:
        lines += ["## Other changes", ""]
        for c, note in signed:
            lines.append(f"- {c['place']}: {note}" if note else
                         f"- {c['place']}: {c['title']}. Not described yet.")
        lines.append("")
    lines += ["## Guides", ""]
    word = {"current": "no change needed", "approved": "updated and approved",
            "ready": "updated, waiting for approval", "work": "being updated",
            "reopened": "being updated again"}
    lines += [f"- {d['title']}: {word[d['status']]}." for d in result["documents"]]
    return "\n".join(lines) + "\n"


def redline(before: str, after: str) -> list[tuple[str, str, list[tuple[str, str]]]]:
    """Lines as (how the line changed, its text, [(equal|ins|del, words)])."""
    # Word numbers the steps itself, so a new number is not a change of text.
    a, b = ([re.sub(r"^(\s*)\d+([.)]\s)", r"\g<1>1\2", line) for line in t.split("\n")]
            for t in (before, after))
    out = []
    junk = len(a) > 2000  # keeps a very long guide from taking minutes
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=junk).get_opcodes():
        if op == "equal":
            out += [("equal", x, [("equal", x)]) for x in a[i1:i2]]
            continue
        old, new = a[i1:i2], b[j1:j2]
        while old or new:
            # Pair a line with the nearby line most like it; what lies between is new.
            like = [difflib.SequenceMatcher(None, old[0][:300], x[:300]).ratio()
                    for x in new[:12]] if old else []
            k = like.index(max(like)) if like and max(like) >= 0.5 else None
            if old and k is None:
                out.append(("del", old[0], [("del", old.pop(0))]))
            elif not old or k:
                out.append(("ins", new[0], [("ins", new.pop(0))]))
            else:
                x, y = old.pop(0), new.pop(0)
                out.append(("equal", y, _words(x, y)))
    return out


def _words(x: str, y: str) -> list[tuple[str, str]]:
    p, q = (re.findall(r"\s+|[^\s]+", t) for t in (x, y))
    if max(len(p), len(q)) > 2000:
        return [("del", x), ("ins", y)]
    runs, gone, new = [], "", ""
    codes = difflib.SequenceMatcher(None, p, q, autojunk=False).get_opcodes()
    for n, (op, i1, i2, j1, j2) in enumerate(codes):
        old, now = "".join(p[i1:i2]), "".join(q[j1:j2])
        # A lone space between two changed words belongs to one change, not between two.
        if op != "equal" or (not old.strip() and (gone or new) and n + 1 < len(codes)):
            gone, new = gone + old, new + now
            continue
        runs += [r for r in (("del", gone), ("ins", new)) if r[1]] + [("equal", old)]
        gone = new = ""
    return runs + [r for r in (("del", gone), ("ins", new)) if r[1]]
