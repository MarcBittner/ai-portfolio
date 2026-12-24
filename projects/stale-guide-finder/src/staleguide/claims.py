"""Turn one sentence of a guide into claims and test each claim against every version.

A claim is a statement about one fact. It is tested against all versions, so the tool can say
not only that a sentence is false but which release made it false.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from .facts import Fact, Snapshot, norm, tick, words

LONGEST = 1500
CRITICAL = {"money", "duration", "approver", "order", "permission", "required"}


@dataclass
class Version:
    label: str
    snap: Snapshot


@dataclass
class Claim:
    kind: str
    verdict: str  # ok false check hold
    text: str
    reason: str
    fact_id: str = ""
    since: str | None = None
    fixes: list[tuple[int, int, str]] | None = None  # None: no wording to offer
    screen: str = ""


@dataclass
class Context:
    heading: str = ""
    screen: str = ""


@dataclass
class Sentence:
    text: str
    start: int
    end: int
    context: Context = field(default_factory=Context)


# --- saying values the way a guide says them ------------------------------------------------

SMALL = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def money(v: float) -> str:
    return f"${v:,.0f}" if v == int(v) else f"${v:,.2f}"


def limit(value: tuple[str, float]) -> str:
    op, v = value
    return {"gt": f"more than {money(v)}", "gte": f"{money(v)} or more",
            "lt": f"less than {money(v)}", "lte": f"{money(v)} or less"}[op]


def duration(hours: float, prefer: str = "") -> str:
    """AP style: one to nine in words, 10 and up in figures."""
    for unit, size in (("week", 168), ("day", 24), ("hour", 1)):
        wanted = unit == prefer if prefer else unit == "day" or (unit == "hour" and hours % 24)
        if wanted and hours % size == 0:
            n = int(hours // size)
            return f"{SMALL[n] if n < 10 else n} {unit}{'' if n == 1 else 's'}"
    if prefer:
        return duration(hours)
    return f"{hours:g} hours"


def plain_list(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def say(fact: Fact) -> str:
    v = fact.value
    if fact.kind == "threshold":
        return limit(v)
    if fact.kind == "duration":
        return duration(v)
    if fact.kind == "required":
        return "required" if v else "optional"
    return str(v)


# --- the patterns a guide uses --------------------------------------------------------------

MONEY = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)(?:\s?(million|k)\b)?", re.I)
BEFORE = [
    ("lte", re.compile(r"\b(?:does not exceed|do not exceed)\s+$", re.I)),
    ("lte", re.compile(r"\b(?:no more than|not more than|up to|at most|a maximum of)\s+$", re.I)),
    ("gte", re.compile(r"\b(?:at least|no less than|not less than|a minimum of)\s+$", re.I)),
    ("gt", re.compile(r"\b(?:exceeds?|exceeding)\s+$", re.I)),
    ("gt", re.compile(r"\b(?:more than|greater than|over|above|in excess of)\s+$", re.I)),
    ("lt", re.compile(r"\b(?:less than|under|below)\s+$", re.I)),
]
AFTER = [
    ("gte", re.compile(r"^\s+(?:or|and) (?:more|above|over|higher|greater|up)\b", re.I)),
    ("lte", re.compile(r"^\s+(?:or|and) (?:less|under|below|lower)\b", re.I)),
]
# With "more than X" and "X or less" the exact amount falls on the lower side of the limit.
SIDE = {"gt": "lower", "lte": "lower", "gte": "upper", "lt": "upper"}
NUM = "|".join(SMALL[1:])
TIME = re.compile(
    rf"\b(\d+|{NUM}|ten|14)[ -](business |working |calendar )?(hour|day|week)s?\b", re.I)
APPROVE = re.compile(
    r"\b(approv\w*|certif\w*|confirm\w*|review\w*|sign\w*|respond\w*|answer\w*|goes? to|sent to"
    r"|send to|routed? to)\b", re.I)
BOLD = re.compile(r"\*\*(.+?)\*\*")
UI_VERB = re.compile(r"\b(?:select|click|choose|press|tap|open|go to|in|on|from)\s+(?:the\s+)?$",
                     re.I)
UI_NOUN = re.compile(r"^\s+(?:button|field|screen|menu|list|tab|box|link|page|option)\b", re.I)
MUST_FILL = (r"\bnot optional\b|\b(?:cannot|can not|can't|may not|must not|do not|don't|never)"
             r"(?: be)?(?: leave| left)?[^.]{0,60}?\b(?:blank|empty)\b")
OPTIONAL = re.compile(r"\b(?<!not )(optional|not required|not mandatory"
                      r"|leave (?:it |this )?blank|(?:can|may) (?:leave|be left)\b[^.]{0,60}?"
                      r"\b(?:blank|empty)|can skip|may skip)\b", re.I)
REQUIRED = re.compile(rf"(?<!not )\b(required|mandatory|must)\b|{MUST_FILL}", re.I)
NOT = re.compile(r"\b(?:no|not|never|without|cannot|skips?|nor)\b|n't\b", re.I)
NOT_APPROVE = re.compile(r"(?:\b(?:no longer|not|never)|n't)\s+(?:\w+\s+)?(?:approve|certify"
                         r"|certifies|confirm|review|sign|go|sent|send|route)", re.I)
MODAL = re.compile(r"\b(cannot|can not(?! only)|can't|may not|must not|can|may)\b", re.I)
VERBS = {"create": "Create", "add": "Create", "view": "Read", "read": "Read", "see": "Read",
         "edit": "Write", "update": "Write", "change": "Write", "delete": "Delete",
         "remove": "Delete", "assign": "Assign", "reassign": "Assign", "share": "Share"}
VERB_NAME = {"Create": "create", "Read": "view", "Write": "edit", "Delete": "delete",
             "Assign": "assign", "Share": "share"}
OWN = re.compile(r"\b(?:their|your|his|her|its) own\b", re.I)
EVERY = re.compile(r"\b(?:all|any|every)\b", re.I)


class Checker:
    def __init__(self, versions: list[Version], rulings: Iterable[str] = ()):
        self.versions = versions
        self.live = versions[-1].snap
        self.rulings = set(rulings)
        self.history: dict[str, list[Fact | None]] = {}
        for i, v in enumerate(versions):
            for fid, fact in v.snap.facts.items():
                self.history.setdefault(fid, [None] * len(versions))[i] = fact
        self.by_label: dict[str, list[str]] = {}
        for fid, line in self.history.items():
            for fact in line:
                if fact and fact.kind in ("screen", "button", "field", "option", "text"):
                    ids = self.by_label.setdefault(norm(str(fact.value)), [])
                    if fid not in ids:
                        ids.append(fid)
        self.screens = {norm(f.name): f.screen for line in self.history.values()
                        for f in line if f and f.kind == "screen"}
        self.conflicts = self._conflicts()

    def last(self, fid: str) -> Fact:
        """The newest version of a fact, also when it is gone."""
        return next(f for f in reversed(self.history[fid]) if f)

    def of(self, kind: str, flow_only: bool = False) -> list[str]:
        return [fid for fid in self.history
                if (f := self.last(fid)).kind == kind and (f.flow or not flow_only)]

    def _judge(self, kind: str, text: str, fid: str, test: Callable[[Fact | None], bool],
               said: str, fixes: list | None = None, reason: str = "", screen: str = "") -> Claim:
        truth = [test(f) for f in self.history[fid]]
        now, fact = self.history[fid][-1], self.last(fid)
        if fid in self.conflicts and fid not in self.rulings:
            return Claim(kind, "hold", text, "The app and the flow disagree about this in "
                         f"{self.versions[-1].label}. Neither value is safe to print yet.", fid,
                         self.conflicts[fid]["since"], None, screen)
        if truth[-1]:
            return Claim(kind, "ok", text, f"Matches the {fact.where}.", fid, None, [], screen)
        since = None
        if True in truth:
            since = self.versions[len(truth) - truth[::-1].index(True)].label
        if not reason:
            is_now = say(now) if now else "no longer there"
            reason = f"The guide says {said}. In the {fact.where}, it is {is_now}."
        if since:
            reason += f" Version {since} changed this."
        else:
            reason += f" This was already wrong in {self.versions[0].label}."
        return Claim(kind, "false", text, reason, fid, since, fixes, screen)

    # -- which rule is this number about? --

    def _weights(self, ids: list[str]) -> tuple[dict[str, frozenset], dict[str, float]]:
        tick()
        vocab = {fid: frozenset().union(*(f.words for f in self.history[fid] if f))
                 for fid in ids}
        count: dict[str, int] = {}
        for ws in vocab.values():
            for w in ws:
                count[w] = count.get(w, 0) + 1
        return vocab, {w: 1 / n for w, n in count.items()}

    def _about(self, sentence: Sentence, among: list[str], pool: list[str],
               at_least: float) -> str | None:
        """The one rule the sentence names, or None when it names none or fits two."""
        vocab, weight = self._weights(pool)
        mine, head = words(sentence.text), words(sentence.context.heading)

        def score(fid: str) -> float:
            return sum(weight[w] * (1 if w in mine else 0.5)
                       for w in vocab[fid] if w in mine or w in head)

        ranked = sorted(((score(fid), fid) for fid in among), reverse=True)
        if not ranked or ranked[0][0] < at_least:
            return None
        if len(ranked) > 1 and ranked[0][0] < 1.25 * ranked[1][0]:
            return None
        return ranked[0][1]

    def _match(self, sentence, pool: list[str], same: Callable[[Fact], bool]):
        exact = [fid for fid in pool if any(f and same(f) for f in self.history[fid])]
        found = self._about(sentence, exact, pool, 0.2)
        # A clearly named rule with another number is a wrong number, not another rule.
        return found or self._about(sentence, pool, pool, 1), exact

    # -- the kinds of claim --

    def _money(self, s: Sentence, flow_only: bool) -> list[Claim]:
        out = []
        pool = self.of("threshold", flow_only)
        for m in MONEY.finditer(s.text):
            value = float(m.group(1).replace(",", "")) * {
                "million": 1e6, "k": 1e3}.get((m.group(2) or "").lower(), 1)
            before, after = s.text[: m.start()], s.text[m.end():]
            op, start, end = "", m.start(), m.end()
            for found, pattern in AFTER:
                if hit := pattern.search(after):
                    op, end = found, m.end() + hit.end()
                    break
            phrase = ""
            if not op:
                for found, pattern in BEFORE:
                    if hit := pattern.search(before):
                        op, start, phrase = found, hit.start(), hit.group().strip().lower()
                        break
            text = s.text[start:end]
            fid, exact = self._match(s, pool, lambda f, v=value: f.value[1] == v)
            if not fid:
                if op or exact:
                    why = ("More than one rule uses this amount, and the sentence does not say "
                           "which one it means." if len(exact) > 1 else
                           "The sentence does not name the rule this amount belongs to."
                           if exact else "No rule in the app or its flows uses this amount.")
                    out.append(Claim("money", "check", text, why))
                continue
            if re.search(r"\bexactly\s+$", before, re.I):
                out.append(Claim("money", "check", text, "The tool does not judge what happens at "
                                 "exactly this amount. Try it in the live app.", fid))
                continue

            def test(f: Fact | None, v=value, o=op) -> bool:
                return bool(f) and f.value[1] == v and (not o or SIDE[o] == SIDE[f.value[0]])

            now = self.history[fid][-1]
            fixes = [_money_fix(s.text, m, op, phrase, start, end, now)] if now else None
            reason = ""
            if now and now.value[1] == value and not test(now):
                side = "is" if SIDE[now.value[0]] == "upper" else "is not"
                reason = (f"The amount is right but the edge is wrong: {now.name} is "
                          f"{limit(now.value)}, so exactly {money(value)} {side} included.")
            claim = self._judge("money", text, fid, test, text, fixes, reason)
            if claim.verdict == "ok" and op:
                above = op in ("gt", "gte")
                rule_above = now.value[0] in ("gt", "gte")
                if (above != rule_above) != bool(NOT.search(s.text)):
                    claim = Claim("money", "check", text, f"The amount is right, but {now.name} "
                                  f"applies to {limit(now.value)}. The tool does not judge what "
                                  "the sentence says about the other side.", fid)
            out.append(claim)
        return out

    def _duration(self, s: Sentence) -> list[Claim]:
        out = []
        pool = self.of("duration")
        for m in TIME.finditer(s.text):
            n = m.group(1).lower()
            count = int(n) if n.isdigit() else 10 if n == "ten" else SMALL.index(n)
            unit = m.group(3).lower()
            hours = count * {"hour": 1, "day": 24, "week": 168}[unit]
            fid, exact = self._match(s, pool, lambda f, h=hours: f.value == h)
            if not fid:
                why = ("The sentence does not say which step this time belongs to." if exact else
                       "No timer in the flows has this length.")
                out.append(Claim("duration", "check", m.group(), why))
                continue
            business = (m.group(2) or "").strip().lower() in ("business", "working")

            def test(f: Fact | None, h=hours, b=business) -> bool:
                return bool(f) and f.value == h and not b

            now = self.history[fid][-1]
            fixes = [(m.start(), m.end(), duration(now.value, unit))] if now else None
            reason = ""
            if business and now and now.value == hours:
                reason = (f"{now.name} runs for {duration(now.value)} on the clock. Flow timers "
                          "count weekends and holidays, not business days.")
            out.append(self._judge("duration", m.group(), fid, test, m.group(), fixes, reason))
        return out

    def _approvers(self, s: Sentence) -> list[Claim]:
        if not APPROVE.search(s.text):
            return []
        names: dict[str, list[str]] = {}
        for fid in self.of("approver"):
            for f in self.history[fid]:
                if f and fid not in names.setdefault(str(f.value), []):
                    names[str(f.value)].append(fid)
        hits, taken = [], []
        for name in sorted(names, key=len, reverse=True):
            for m in re.finditer(rf"\b{re.escape(name)}(s?)\b", s.text, re.I):
                if all(m.end() <= a or m.start() >= b for a, b in taken):
                    taken.append((m.start(), m.end()))
                    hits.append((m, name))
        hits.sort(key=lambda h: h[0].start())
        if hits and NOT_APPROVE.search(s.text) and not MONEY.search(s.text):
            return [Claim("approver", "check", hits[0][0].group(), "The sentence says who does "
                          "not approve. The tool only tests who does.")]
        out, seen, order = [], set(), []
        for m, name in hits:
            ids = names[name]
            fid = next((i for i in ids if (f := self.history[i][-1]) and str(f.value) == name),
                       ids[0])
            order.append(fid)
            now = self.history[fid][-1]
            fixes = None
            if now:
                new = str(now.value) + m.group(1)
                fixes = [(m.start(), m.end(), new if m.group()[0].isupper() else new.lower())]
            claim = self._judge(
                "approver", m.group(), fid,
                lambda f, n=name: bool(f) and str(f.value) == n, m.group(), fixes,
                "" if now else f"{name} no longer approves anything in this flow.")
            if name not in seen:
                out.append(claim)
            elif claim.fixes and claim.verdict == "false":
                next(c for c in out if c.fact_id == fid).fixes.extend(claim.fixes)
            seen.add(name)
        steps = [self.history[fid][-1] for fid in dict.fromkeys(order)]
        steps = self._as_said(s.text, steps, hits)
        if len(steps) > 1 and all(steps) and len({f.flow for f in steps}) == 1:
            right = sorted(steps, key=lambda f: f.order)
            if steps == right:
                out.append(Claim("order", "ok", "order of approval", "Matches the order of the "
                                 f"steps in the {steps[0].flow} flow.", steps[0].id))
            else:
                out.append(Claim("order", "false", "order of approval",
                                 "The flow asks in this order: "
                                 f"{', then '.join(str(f.value) for f in right)}.", steps[0].id))
        return out

    @staticmethod
    def _as_said(text: str, steps: list, hits: list) -> list:
        """The approvers in the order the sentence gives them, or nothing when it gives none."""
        turn = re.search(r"\b(after|before)\b", text, re.I)
        if not turn:
            return steps if re.search(r"\bthen\b|\bfollowed by\b", text, re.I) else []
        named = re.match(r"\s+(?:the |your |their )?$", text[turn.end(): next(
            (m.start() for m, _ in hits if m.start() > turn.end()), turn.end())], re.I)
        if len(steps) != 2 or not named:
            return []
        leads = turn.start() < hits[0][0].start()
        forward = leads == (turn.group().lower() == "after")
        return steps if forward else steps[::-1]

    def _label_hits(self, s: Sentence) -> list[tuple[str, int, int]]:
        hits = [(m.group(1), m.start(1), m.end(1)) for m in BOLD.finditer(s.text)]
        hits += [(m.group(1), m.start(1), m.end(1))
                 for m in re.finditer(r"[\"\u201c]([^\"\u201c\u201d]{2,60})[\"\u201d]", s.text)
                 if norm(m.group(1)) in self.by_label]
        if hits:
            return hits
        # No bold and no quotes: accept a known label right after a verb such as "select".
        for m in re.finditer(r"\b[A-Z]", s.text):
            before, rest = s.text[: m.start()], s.text[m.start():]
            if not UI_VERB.search(before):
                continue
            tokens = list(re.finditer(r"[\w'/&-]+", rest))[:6]
            for t in reversed(tokens):
                if norm(rest[: t.end()]) in self.by_label:
                    hits.append((rest[: t.end()], m.start(), m.start() + t.end()))
                    break
        return hits

    def _labels(self, s: Sentence) -> tuple[list[Claim], str]:
        """Label claims, and the screen the reader is on after this sentence."""
        out = []
        hits = self._label_hits(s)
        screen = after = s.context.screen
        for label, a, _ in hits:
            if norm(label) in self.screens and re.search(
                    r"\b(on|in|from) the \W*$", s.text[:a], re.I):
                screen = after = self.screens[norm(label)]
        for label, a, b in hits:
            ids = self.by_label.get(norm(label), [])
            tail = s.text[b:].lstrip('*"\u201d')
            tail = tail if tail.startswith(" ") else " " + tail
            if not ids:
                if UI_NOUN.match(tail) or re.search(
                        r"\b(select|click|press|tap)\s+(the\s+)?\W*$", s.text[:a], re.I):
                    out.append(Claim("label", "check", label,
                                     "No screen in any version has this wording."))
                continue
            if re.match(r"^\s+(screen|page)\b", tail, re.I) and norm(label) in self.screens:
                ids = [i for i in ids if self.last(i).kind == "screen"] or ids
                after = self.screens[norm(label)]
            here = [i for i in ids if self.last(i).screen == screen]
            use = here or ids
            wanted = norm(label)

            def test(f: Fact | None, wanted=wanted) -> bool:
                return bool(f) and norm(str(f.value)) == wanted

            good = [i for i in use if test(self.history[i][-1])]
            if good and (here or len(good) == len(use)):
                fid = good[0]
                out.append(self._judge("label", label, fid, test, label,
                                       screen=self.last(fid).screen))
                after = self.last(fid).extra.get("to") or after
                continue
            if good:
                places = sorted({self.last(i).where for i in use})
                out.append(Claim("label", "check", label, f"{plain_list(places)} both had this "
                                 "wording and only one still does. Name the screen in the "
                                 "sentence or the heading."))
                continue
            fid = use[0]
            now = {str(f.value) for i in use if (f := self.history[i][-1])}
            fixes, reason = None, ""
            if len(now) == 1:
                fixes = [(a, b, now.pop())]
                reason = (f"On the {self.last(fid).where}, {label} now reads "
                          f"{self.last(fid).value}.")
            elif not now:
                moved = [f for i in ids if (f := self.history[i][-1]) and test(f)]
                reason = (f"{label} is gone from the {self.last(fid).where}"
                          + (f" and is now on the {moved[0].where}." if moved else "."))
            out.append(self._judge("label", label, fid, test, label, fixes, reason,
                                   self.last(fid).screen))
        return out, after

    def _required(self, s: Sentence, labels: list[Claim]) -> list[Claim]:
        free, must = OPTIONAL.search(s.text), REQUIRED.search(s.text)
        if not (free or must):
            return []
        out = []
        for c in labels:
            fid = c.fact_id.rsplit("|", 1)[0] + "|required"
            if fid not in self.history or not c.fact_id.endswith("|label"):
                continue
            hit = free or must
            if free and must:
                out.append(Claim("required", "check", c.text, "The sentence says both optional "
                                 "and required. Split it.", fid))
                continue
            fixes = None
            if hit.group().lower() in ("optional", "not required", "required"):
                new = "optional" if must else "required"
                fixes = [(hit.start(), hit.end(), new)]
            now = self.history[fid][-1]
            if not now:
                continue
            state = "required" if now.value else "optional"
            out.append(self._judge(
                "required", hit.group(), fid,
                lambda f, r=bool(must): bool(f) and f.value == r, hit.group(), fixes,
                f"{self.last(c.fact_id).value} is {state} on the {now.where}."))
        return out

    def _permissions(self, s: Sentence) -> list[Claim]:
        roles = [fid for fid in self.of("role")
                 if re.search(rf"\b{re.escape(self.last(fid).name)}s?\b", s.text, re.I)]
        modals = list(MODAL.finditer(s.text))
        if len(roles) != 1 or not modals:
            return []
        tables = {self.last(i).extra["table"] for i in self.of("privilege")}
        named = [t for t in tables if re.search(rf"\b{re.escape(t)}s?\b", s.text, re.I)]
        named = named or [t for t in tables
                          if re.search(rf"\b{re.escape(t.split()[-1])}s?\b", s.text, re.I)]
        if len(named) != 1:
            return []
        table, rid, out = named[0], roles[0], []
        role = self.last(rid).name
        for i, m in enumerate(modals):
            end = modals[i + 1].start() if i + 1 < len(modals) else len(s.text)
            part = s.text[m.end():end]
            verbs = [(v, VERBS[v.group().lower()]) for v in re.finditer(r"\b[a-z]+\b", part, re.I)
                     if v.group().lower() in VERBS]
            allowed = m.group().lower() in ("can", "may")
            own, every = OWN.search(part), EVERY.search(part)
            for v, verb in verbs:
                fid = f"{rid}|{verb}|{table}"
                self.history.setdefault(fid, [None] * len(self.versions))
                facts = self.history[fid]

                def scope(f: Fact, own=own, every=every) -> bool:
                    return not (own and f.value != "Basic") and not (every and f.value != "Global")

                truth = [(bool(f) and scope(f)) if allowed else not f for f in facts]
                now = facts[-1]
                text = f"{m.group()} {v.group()}"
                at = now or next((f for f in reversed(facts) if f), None) or self.last(rid)
                if truth[-1] and allowed and re.search(
                        rf"\bonly\s+(?:the\s+|an?\s+)?{re.escape(role)}", s.text, re.I):
                    out.append(Claim("permission", "check", text, f"The {role} role can do this. "
                                     "The tool does not test that no other role can.", at.id))
                    continue
                if truth[-1]:
                    out.append(Claim("permission", "ok", text, f"Matches the {at.where}.",
                                     at.id))
                    continue
                since = None
                if True in truth:
                    since = self.versions[len(truth) - truth[::-1].index(True)].label
                fixes = None
                if bool(now) == allowed and own and now.value == "Global":
                    fixes = [(m.end() + own.start(), m.end() + own.end(), "all")]
                elif bool(now) == allowed and every and now.value == "Basic":
                    fixes = [(m.end() + every.start(), m.end() + every.end(), "their own")]
                elif bool(now) != allowed and len(verbs) == 1:
                    fixes = [(m.start(), m.end(), "can" if now else "cannot")]
                reach = {"Basic": "their own", "Global": "all"}.get(
                    now.value if now else "", "their business unit's")
                fact = (f"can {VERB_NAME[verb]} {reach} {table}s" if now
                        else f"cannot {VERB_NAME[verb]} {table}s")
                reason = f"The {role} role {fact}."
                reason += (f" Version {since} changed this." if since else
                           f" This was already wrong in {self.versions[0].label}.")
                out.append(Claim("permission", "false", text, reason, at.id, since, fixes))
        for fid in [f for f, line in self.history.items() if not any(line)]:
            del self.history[fid]
        return out

    # -- one sentence --

    def check(self, s: Sentence) -> tuple[list[Claim], str]:
        tick()
        if len(s.text) > LONGEST:
            return [Claim("length", "check", s.text[:60], f"This sentence is longer than "
                          f"{LONGEST:,} characters. Split it so it can be tested.")
                    ], s.context.screen
        labels, screen = self._labels(s)
        claims = labels + self._required(s, labels) + self._money(s, False)
        claims += self._duration(s) + self._approvers(s) + self._permissions(s)
        return claims, screen

    def suggest(self, s: Sentence, claims: list[Claim]) -> str | None:
        """New wording, offered only when every wrong part has a fix and the result passes."""
        wrong = [c for c in claims if c.verdict != "ok"]
        if not wrong or any(c.verdict != "false" or not c.fixes for c in wrong):
            return None
        text = s.text
        for a, b, new in sorted({f for c in wrong for f in c.fixes}, reverse=True):
            text = text[:a] + new + text[b:]
        again, _ = self.check(Sentence(text, 0, len(text), s.context))
        return text if again and all(c.verdict == "ok" for c in again) else None

    # -- does the release agree with itself? --

    def _conflicts(self) -> dict[str, dict]:
        """Amounts and times printed on a live screen, tested against the live flows."""
        self.conflicts = {}
        found = {}
        for text_fact in list(self.live.facts.values()):
            if text_fact.kind not in ("text", "field", "button"):
                continue
            s = Sentence(str(text_fact.value), 0, len(str(text_fact.value)))
            if not (MONEY.search(s.text) or TIME.search(s.text)):
                continue
            for c in self._money(s, True) + self._duration(s):
                now = self.history[c.fact_id][-1] if c.fact_id else None
                if c.verdict == "false" and now:
                    found[c.fact_id] = {
                        "fact_id": c.fact_id, "since": c.since or self.versions[-1].label,
                        "screen_fact": text_fact, "flow_fact": now, "said": c.text}
        return found


def _money_fix(text, m, op, phrase, start, end, now: Fact) -> tuple[int, int, str]:
    new_op, value = now.value
    amount = money(value)
    if not op or SIDE[op] == SIDE[new_op]:
        return m.start(), m.end(), amount
    up, upper = op in ("gt", "gte"), SIDE[new_op] == "upper"
    if phrase.startswith("exceed"):
        verb = {"exceed": "reach", "exceeds": "reaches", "exceeding": "reaching"}[phrase]
        return start, end, f"{verb} {amount}"
    if phrase.endswith("not exceed"):
        return start, end, f"{'is' if phrase.startswith('does') else 'are'} less than {amount}"
    if up != upper:
        return start, end, f"{'more' if up else 'less'} than {amount}"
    new = f"{amount} or {'more' if up else 'less'}"
    before = re.findall(r"[a-z]+", text[:start].lower())
    joins = {"of", "is", "are", "for", "at", "was", "totals", "total", "costs", "cost", "worth",
             "to"}
    glue = "" if not before or before[-1] in joins else "of "
    return start, end, glue + new
