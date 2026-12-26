"""Turns a reading of an order into a proposed docket: what moves, what stays, and what a person must settle."""
import hashlib
import json
import re
from dataclasses import replace
from datetime import date, timedelta

from .counting import closed, count, show
from .reader import (
    DAYS,
    NAMES,
    SETTINGS,
    Op,
    find_dates,
    find_events,
    find_lengths,
    is_old,
    read_order,
    refuses_change,
    scope,
    sentence_at,
)

SEQUENCE = [("expert", "discovery_close"), ("rebuttal", "discovery_close"), ("discovery_close", "dispositive"),
            ("dispositive", "final_pretrial"), ("mediation", "trial"), ("final_pretrial", "trial")]
SCOPES = ("shift_all", "vacate_all", "keep_all", "stay")
DUE_SOON = 14


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def _day(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def custom_names(docket: list[dict]) -> dict[str, str]:
    """Names on this docket that the general vocabulary would miss or mix up."""
    out = {}
    keys = [e["key"] for e in docket]
    for e in docket:
        name = e["name"].lower()
        generic = [k for s, t, k in find_events(e["name"]) if s == 0 and t == len(e["name"])]
        if e["key"] not in NAMES:
            out[name] = e["key"]
        elif keys.count(e["key"]) > 1 and not generic:
            out[name] = "@" + e["id"]
    return out


def verify(raw, text: str, names: dict[str, str]) -> tuple[Op | None, str]:
    """A model's claim counts only if the order's own words carry it. Returns the operation or the reason it is refused."""
    if not isinstance(raw, dict):
        return None, "This is not a change the program can read."
    action, key, quote = str(raw.get("action", "")), str(raw.get("key") or ""), str(raw.get("quote") or "").strip()
    if action not in ("set", "shift", "vacate", "count", "keep", *SCOPES):
        return None, "This is not a change the program can read."
    words = [re.escape(w) for w in quote.split()]
    m = re.search(r"\s+".join(words), text) if len(quote) >= 8 else None
    if not m:
        return None, "The quoted words are not in the order."
    a, b = sentence_at(text, m.start())
    sentence, found = text[a:b], text[m.start():m.end()]
    op = Op(action, key, clause=" ".join(sentence.split()), start=a + len(sentence) - len(sentence.lstrip()),
            end=a + len(sentence.rstrip()), by="model")
    if action in ("keep", "keep_all"):
        return (op, "") if refuses_change(sentence) in ("kept", "denied") else (None, "The quote does not say that anything stays.")
    if (why := refuses_change(sentence)) in ("denied", "asked"):
        return None, "The sentence says the request was denied." if why == "denied" else "The sentence reports a request, not an order."
    if action in SCOPES:
        if action == "stay":
            return (op, "") if re.search(r"\bstayed\b", sentence, re.I) else (None, "The quote does not stay the case.")
        if not scope(sentence):
            return None, "The quote does not speak of all deadlines."
        mine = next((o for o in read_order(sentence, names).ops if o.action == action), None)
        if not mine or action == "shift_all" and raw.get("days") != mine.days:
            return None, "The quote does not carry this change for all deadlines."
        return replace(mine, clause=op.clause, start=op.start, end=op.end, by="model"), ""

    keys = {k for _, _, k in find_events(sentence, names)}
    op.name = NAMES.get(key, "")
    if key not in keys:
        label = op.name or next((n for n, k in names.items() if k == key), key) or "a deadline"
        return None, f"The quote does not name {label.lower()}."
    if action == "vacate":
        return (op, "") if re.search(r"vacat|strick|cancel|stay|remov", sentence, re.I) else (None, "The quote does not take this off.")
    if action == "set":
        try:
            op.date = date.fromisoformat(str(raw.get("date")))
        except ValueError:
            return None, "The new date is not a date."
        here = [h for h in find_dates(found) if h.date == op.date]
        if not here:
            return None, f"{show(op.date)} is not in the quote."
        if all(is_old(sentence, h) for h in find_dates(sentence) if h.date == op.date):
            return None, f"{show(op.date)} is the old date in that sentence."
        op.weekday = next((h.weekday for h in find_dates(sentence) if h.date == op.date), None)
        return op, ""
    days = raw.get("days")
    if not isinstance(days, int) or isinstance(days, bool) or days not in [n for _, _, n in find_lengths(found)]:
        return None, "The number of days is not in the quote."
    op.days = days
    if action == "count":
        mine = next((o for o in read_order(sentence, names).ops if o.action == "count" and o.key == key and o.days == days), None)
        if not mine:
            return None, "The quote does not say what the days are counted from."
        op.anchor, op.direction = mine.anchor, mine.direction
    return op, ""


def _same(a: Op, b: Op) -> bool:
    return (a.action, a.key, a.date, a.days, a.anchor, a.direction) == (b.action, b.key, b.date, b.days, b.anchor, b.direction)


def _says(o: Op) -> str:
    what = {"set": f"on {show(o.date)}" if o.date else "", "shift": f"extended by {o.days} days", "vacate": "taken off",
            "count": f"{o.days} days {o.direction} {'the order' if o.anchor == 'order' else NAMES.get(o.anchor, o.anchor).lower()}",
            "shift_all": f"all deadlines extended by {o.days} days", "vacate_all": "all deadlines taken off", "stay": "the case is stayed"}
    return what.get(o.action, o.action)


class _Plan:
    def __init__(self, docket: list[dict], text: str, today: date, model_ops, decisions: dict[str, str]):
        self.docket, self.text, self.today, self.decisions = docket, text, today, decisions
        self.by_id = {e["id"]: e for e in docket}
        self.names = custom_names(docket)
        self.holds: list[dict] = []
        self.refused: list[dict] = []
        self.waiting: set[str] = set()
        self.reading = read_order(text, self.names)
        ops = self.reading.ops
        if model_ops is not None:
            ops = self._compare(ops, model_ops)
        self.ops = ops

    def label(self, key: str) -> str:
        if key.startswith("@"):
            return self.by_id[key[1:]]["name"]
        return next((e["name"] for e in self.docket if e["key"] == key), None) or NAMES.get(key, key)

    def hold(self, kind: str, op: Op | None, question: str, options: list[tuple[str, str]], suggested: str, *,
             waits: list[str] = (), span: tuple[int, int] | None = None) -> str | None:
        """Returns the reader's answer, or None and marks the deadlines that wait for it."""
        start, end = span or (op.start, op.end)
        hid = f"{kind}:{op.key if op else ''}:{start}"
        answer = self.decisions.get(hid)
        if answer not in [v for v, _ in options]:
            answer = None
            self.waiting |= set(waits)
        self.holds.append({"id": hid, "kind": kind, "question": question, "start": start, "end": end, "answer": answer,
                           "suggested": suggested, "options": [{"value": v, "label": t} for v, t in options]})
        return answer

    # The model's reading against the rules' reading.
    def _compare(self, rules: list[Op], raw_ops) -> list[Op]:
        good: list[Op] = []
        for raw in raw_ops if isinstance(raw_ops, list) else []:
            op, why = verify(raw, self.text, self.names)
            if op:
                if not any(_same(op, x) for x in good):
                    good.append(op)
            else:
                r = raw if isinstance(raw, dict) else {}
                key = str(r.get("key") or "")
                try:
                    d = show(date.fromisoformat(str(r.get("date"))))
                except ValueError:
                    d = ""
                self.refused.append({
                    "claim": f"{self.label(key) if key and not key.startswith('@') else 'Change'}{f' to {d}' if d else ''}"[:120],
                    "quote": str(r.get("quote") or "")[:300], "reason": why})
        # A refused or absent claim never hides a change that the fixed rules see.
        out = list(good)
        for r in rules:
            if any(_same(r, g) for g in good):
                continue
            rival = next((g for g in good if g.key == r.key and g.action not in ("keep", "keep_all") and g.start == r.start), None)
            # A weekday that does not fit is asked about later; one sentence gets one question.
            odd = r.action == "set" and r.date and r.weekday is not None and r.date.weekday() != r.weekday
            if r.action in ("keep", "keep_all") or odd and not rival:
                out.append(r)
                continue
            name = self.label(r.key) if r.key else "All deadlines"
            options = [("rules", f"Use this: {_says(r)}")]
            if rival:
                options.append(("model", f"Use the model's reading: {_says(rival)}"))
            options.append(("none", "The order does not say this"))
            waits = self.targets(r) or [e["id"] for e in self.docket if e["kind"] == "order" and not e["done"]]
            answer = self.hold("missed", r, f"The model and the fixed rules read this differently. {name}: the rules read “{_says(r)}”.",
                               options, "rules", waits=waits)
            if answer == "rules" or answer is None and r.action == "set":
                out.append(r)
            if rival and answer in ("rules", "none", None):
                out = [o for o in out if o is not rival]
        return out

    def targets(self, op: Op) -> list[str]:
        if op.key.startswith("@"):
            return [op.key[1:]]
        return [e["id"] for e in self.docket if e["key"] == op.key]

    def run(self) -> dict:
        self.change: dict[str, tuple[str, date | None, Op, list[str]]] = {}
        self.fresh: list[dict] = []
        self.stay = False
        self._scopes()
        self._singles()
        self._unread()
        return self._result()

    def _open_court(self) -> list[dict]:
        return [e for e in self.docket if e["kind"] == "order" and not e["done"] and not e["off"] and e["date"]]

    def _scopes(self):
        explicit = {o.key for o in self.ops if o.action in ("set", "shift", "vacate", "count")}
        for op in self.ops:
            if op.action == "stay" and not any(o.action == "vacate_all" for o in self.ops):
                mine = [e for e in self._open_court()]
                self.stay = True
                if mine and self.hold("stay", op, "The order stays the case but does not say what happens to the dates. "
                                      "Take the court's dates off the calendar?",
                                      [("keep", "Keep them until the court says more"), ("off", "Take them off")], "keep",
                                      waits=[e["id"] for e in mine]) == "off":
                    for e in mine:
                        self.change[e["id"]] = ("off", None, op, ["The order stays the case."])
            elif op.action == "stay":
                self.stay = True
            elif op.action in ("shift_all", "vacate_all"):
                skip = set(op.excepted)
                settings = [e for e in self._open_court() if e["key"] in SETTINGS and e["key"] not in skip | explicit]
                if op.action == "shift_all" and not op.settings and settings:
                    names = " and ".join(e["name"].lower() for e in settings)
                    if self.hold("trial_scope", op, f"The order moves “all deadlines” but does not name the {names}. Do they move too?",
                                 [("stay", "No, they stay"), ("move", "Yes, they move")], "stay",
                                 waits=[e["id"] for e in settings]) != "move":
                        skip |= {e["key"] for e in settings}
                for e in self._open_court():
                    if e["key"] in skip | explicit:
                        continue
                    if op.action == "vacate_all":
                        self.change[e["id"]] = ("off", None, op, ["The order takes all deadlines off."])
                    elif _day(e["date"]) < (self.reading.order_date or self.today):
                        continue
                    else:
                        c = count(_day(e["date"]), op.days)
                        self.change[e["id"]] = ("moves", c.date, op, [f"The order extends all deadlines by {op.days} days.", *c.steps])

    def _singles(self):
        seen: dict[str, Op] = {}
        later: list[tuple[Op, str | None]] = []
        for op in self.ops:
            if op.action not in ("set", "shift", "vacate", "count", "keep"):
                continue
            ids = self.targets(op)
            if op.action == "keep":
                self._check_kept(op, ids)
                continue
            open_ids = [i for i in ids if not self.by_id[i]["done"]]
            if len(open_ids) > 1:
                pick = self.hold("which", op, f"Several deadlines on the calendar fit “{NAMES.get(op.key, op.key)}”. Which one does the order mean?",
                                 [(i, self.by_id[i]["name"]) for i in open_ids] + [("none", "None of them")], open_ids[0], waits=open_ids)
                if pick in (None, "none"):
                    continue
                ids = [pick]
            elif open_ids:
                ids = open_ids
            elif ids:
                e = self.by_id[ids[0]]
                if self.hold("done", op, f"{e['name']} is marked done, but the order speaks of it again. Open it again?",
                             [("no", "No, leave it done"), ("yes", "Yes, open it with the new date")], "yes", waits=ids[:1]) != "yes":
                    continue
                ids = ids[:1]
            target = ids[0] if ids else None
            slot = target or op.key
            prior = seen.get(slot)
            if prior:
                if _same(prior, op) or prior.date and prior.date == op.date:
                    continue
                pick = self.hold("two_dates", op, f"The order says two things about {self.label(op.key).lower()}: "
                                 f"{_says(prior)}, and {_says(op)}. Which one holds?",
                                 [("first", f"The first: {_says(prior)}"), ("second", f"The second: {_says(op)}")],
                                 "first" if (prior.date or date.max) <= (op.date or date.max) else "second", waits=[slot])
                if pick == "second":
                    later = [x for x in later if x[1] != target or x[0].key != op.key] + [(op, target)]
                continue
            seen[slot] = op
            later.append((op, target))
        for op, target in sorted(later, key=lambda x: x[0].action == "count"):
            self._apply(op, target)

    def _check_kept(self, op: Op, ids: list[str]):
        if not op.date or len(ids) != 1 or self.by_id[ids[0]]["date"] == _iso(op.date) or self.by_id[ids[0]]["done"]:
            return
        e = self.by_id[ids[0]]
        now = show(_day(e["date"])) if e["date"] else "no date"
        if self.hold("calendar_differs", op, f"The order says {e['name'].lower()} stays on {show(op.date)}, but the calendar has {now}. "
                     "One of them is wrong.", [("order", f"Use {show(op.date)}"), ("calendar", f"Keep {now}")], "order",
                     waits=[e["id"]]) == "order":
            self.change[e["id"]] = ("moves", op.date, op, ["The calendar did not match the order. The order's date is used."])

    def _apply(self, op: Op, target: str | None):
        e = self.by_id.get(target) if target else None
        slot = target or f"new-{op.key}"
        name = e["name"] if e else self.label(op.key)
        why: list[str] = []
        day: date | None = None
        if op.action == "vacate":
            if e:
                self.change[slot] = ("off", None, op, ["The order takes this date off."])
            return
        if op.action == "set":
            day = op.date
            why = [f"The order sets {show(day)}."]
            if op.weekday is not None and day.weekday() != op.weekday:
                near = min((day + timedelta(days=i) for i in range(-3, 4)
                            if (day + timedelta(days=i)).weekday() == op.weekday), key=lambda x: abs((x - day).days))
                keep = [("keep", f"Keep {show(_day(e['date']))} until the court clarifies")] if e and e["date"] else [("keep", "Add no date yet")]
                pair = sorted([near, day])
                pick = self.hold("weekday", op, f"{name}: the order says {DAYS[op.weekday].title()}, but {day:%B} {day.day}, {day.year} "
                                 f"is a {day:%A}. Which date goes on the calendar?",
                                 [(_iso(x), show(x)) for x in pair] + keep, _iso(pair[0]), waits=[slot])
                if pick == "keep":
                    return
                if pick:
                    day = _day(pick)
                    why = [f"The order's weekday and date do not agree. You chose {show(day)}."]
            if day < (self.reading.order_date or self.today):
                if self.hold("past", op, f"{name}: {show(day)} is before the order itself. Is it history, or a mistake in the order?",
                             [("history", "History, it changes nothing"), ("use", "Use it")], "history", waits=[slot]) != "use":
                    return
        elif op.action == "shift":
            if not e or not e["date"]:
                self._ask_unread(op.start, op.end, None, "The order extends a deadline that has no date on this calendar.", op.clause)
                return
            c = count(_day(e["date"]), op.days)
            day, why = c.date, [f"The order extends this by {op.days} days.", *c.steps]
        elif op.action == "count":
            if op.anchor == "order":
                base = self.reading.order_date
            else:
                ids = self.targets(Op("", op.anchor))
                base = self._after(ids[0]) if ids else next((f["day"] for f in self.fresh if f["key"] == op.anchor), None)
                if ids and self._waits(ids[0]):
                    self.waiting.add(slot)
            if not base:
                what = "the order carries no date line" if op.anchor == "order" else f"{self.label(op.anchor).lower()} has no date"
                self._ask_unread(op.start, op.end, None, f"{name} is counted in days, but {what}.", op.clause)
                return
            c = count(base, op.days, op.direction)
            day, why = c.date, [f"The order counts this from {'its own date' if op.anchor == 'order' else self.label(op.anchor).lower()}.", *c.steps]
        if e:
            self.change[slot] = ("moves", day, op, why)
        else:
            self.fresh.append({"id": slot, "key": op.key, "name": name, "day": day, "op": op, "why": why})

    def _unread(self):
        seen = set()
        for u in self.reading.unread:
            if u.date and (u.date, u.clause) in seen:
                continue
            seen.add((u.date, u.clause))
            if u.date and u.date < self.today:
                continue
            if any(o.by == "model" and o.start <= u.start < o.end and (o.date == u.date) for o in self.ops):
                continue
            self._ask_unread(u.start, u.end, u.date, u.reason, u.clause)

    def _ask_unread(self, start: int, end: int, day: date | None, reason: str, clause: str):
        options = [("nothing", "It changes nothing on this calendar")]
        if day:
            options.append(("new", f"Add a new deadline on {show(day)}"))
            options += [(f"entry:{e['id']}", f"It is the new date for: {e['name']}") for e in self.docket if not e["done"]]
        op = Op("set", "", date=day, clause=clause, start=start, end=end)
        ordered = re.search(r"\b(?:shall|must|due)\b", clause, re.I) and "asked for" not in reason
        quote = self.text[start:end]
        pick = self.hold("unread", op, f"“{quote if day else clause[:160]}”: {reason}", options,
                         "new" if day and ordered else "nothing")
        if pick == "new":
            words = " ".join(re.sub(re.escape(quote), "", clause, flags=re.I).split()).strip(" .,;")
            words = re.sub(r"^\(?\d+[.)]\s*|\b(?:by|on|before|no later than)$", "", words, flags=re.I).strip()
            self.fresh.append({"id": f"new-{start}", "key": "", "name": words[:80] or "New deadline", "day": day, "op": op,
                               "why": [f"The order names {show(day)}. You added it as a new deadline."]})
        elif pick and pick.startswith("entry:"):
            self.change[pick[6:]] = ("moves", day, op, [f"You tied {show(day)} in the order to this deadline."])

    # Dates after the order. A counted deadline follows its anchor, whatever moved the anchor.
    def _after(self, eid: str) -> date | None:
        e = self.by_id[eid]
        if eid in self.change:
            return self.change[eid][1]
        if e["kind"] == "rule" and not e["done"]:
            base = self._after(e["anchor"])
            if base == _day(self.by_id[e["anchor"]]["date"]):
                return _day(e["date"])
            return count(base, e["days"], e["direction"]).date if base else None
        return _day(e["date"])

    def _waits(self, eid: str) -> bool:
        e = self.by_id[eid]
        return eid in self.waiting or eid not in self.change and e["kind"] == "rule" and not e["done"] and self._waits(e["anchor"])

    def _reason(self, e: dict) -> list[str]:
        if e["id"] in self.change:
            return self.change[e["id"]][3]
        if e["done"]:
            return ["Marked done."]
        if e["kind"] == "rule":
            a = self.by_id[e["anchor"]]
            base = self._after(a["id"])
            head = f"{e['source']}: {e['days']} days {e['direction']} “{a['name']}”."
            return [head, *(count(base, e["days"], e["direction"]).steps if base else [f"“{a['name']}” has no date, so this has none."])]
        if e["kind"] == "service":
            c = count(_day(e["trigger"]), e["days"], e["direction"], mail=e["mail"])
            return [f"{e['source']}: counted from the day the papers were served. A new order date does not change that day.", *c.steps]
        if e["kind"] == "agreed":
            return [f"{e['source']}. The order does not change it."]
        return [f"Set by the court: {e['source']}. A deadline the court has set stays until the court changes it, even when trial moves."]

    def _result(self) -> dict:
        rows, after = [], {}
        for e in self.docket:
            day = self._after(e["id"])
            before = _day(e["date"])
            touched = self.change.get(e["id"])
            if self._waits(e["id"]):
                status = "waits"
            elif e["done"] and not touched:
                status = "done"
            elif day == before:
                status = "stays"
            else:
                status = "moves" if day else "off"
            why = self._reason(e)
            if touched and status == "stays":
                why = [*why, "The calendar already has this date."]
            op = touched[2] if touched else None
            rows.append({"id": e["id"], "name": e["name"], "key": e["key"], "kind": e["kind"], "source": e["source"],
                         "before": e["date"], "after": _iso(day), "status": status, "why": why, "warnings": [],
                         "explicit": bool(touched), "start": op.start if op else None, "end": op.end if op else None})
        for f in self.fresh:
            rows.append({"id": f["id"], "name": f["name"], "key": f["key"], "kind": "order", "source": "This order", "before": None,
                         "after": _iso(f["day"]), "status": "waits" if f["id"] in self.waiting else "new", "why": f["why"], "warnings": [],
                         "explicit": True, "start": f["op"].start, "end": f["op"].end})
        for r in rows:
            if r["status"] != "done" and r["after"] and r["key"] in NAMES:
                after.setdefault(r["key"], (_day(r["after"]), r))
        self._warn(rows, after)
        moved = [r for r in rows if r["status"] in ("moves", "off", "new")]
        print_ = hashlib.sha256(json.dumps([[r["id"], r["after"], r["status"]] for r in rows]).encode()).hexdigest()[:16]
        return {"rows": rows, "holds": self.holds, "refused": self.refused, "fingerprint": print_,
                "ready": all(h["answer"] for h in self.holds) and bool(moved), "changes": len(moved),
                "order_date": _iso(self.reading.order_date)}

    def _warn(self, rows: list[dict], after: dict):
        trial_moved = any(r["key"] == "trial" and r["status"] in ("moves", "off") for r in rows)
        for r in rows:
            day, before = _day(r["after"]), _day(r["before"])
            if not day or r["status"] in ("done", "waits"):
                continue
            left = (day - self.today).days
            if left < 0:
                r["warnings"].append("This date has already passed.")
            elif r["status"] == "stays" and trial_moved and left <= DUE_SOON:
                r["warnings"].append(f"Still due in {left} days. Moving the trial does not move it.")
            if r["status"] == "moves" and before and day < before:
                r["warnings"].append("Earlier than before.")
            fixed = r["explicit"] and self._is_fixed(r)
            if fixed and (name := closed(day, "after")):
                r["warnings"].append(f"The order names {name}. Rule 6(a) counts days; a date the court names does not roll to Monday. "
                                     "Plan for the open day before.")
            if self.stay and r["status"] == "stays" and r["kind"] in ("service", "agreed"):
                r["warnings"].append("The case is stayed. Check with the other side whether this still runs.")
        for first, second in SEQUENCE:
            if first not in after or second not in after:
                continue
            (a, ra), (b, rb) = after[first], after[second]
            if "waits" in (ra["status"], rb["status"]) or a <= b:
                continue
            if second == "dispositive":
                rb["warnings"].append(f"Falls before discovery closes on {show(a)}. Ask the court for a new date.")
            else:
                ra["warnings"].append(f"Falls after “{rb['name']}” on {show(b)}. Ask the court for a new date.")

    def _is_fixed(self, r: dict) -> bool:
        op = self.change[r["id"]][2] if r["id"] in self.change else None
        return r["status"] == "new" or bool(op and op.action in ("set", "keep"))


def make_plan(docket: list[dict], text: str, today: date, *, model_ops=None, decisions: dict[str, str] | None = None) -> dict:
    return _Plan(docket, text, today, model_ops, decisions or {}).run()


def apply_plan(docket: list[dict], plan: dict, source: str) -> list[dict]:
    """The docket after approval. Deadlines are never deleted: one that is taken off keeps its line without a date."""
    rows = {r["id"]: r for r in plan["rows"]}
    out = []
    for e in docket:
        r = rows[e["id"]]
        if r["status"] == "done":
            out.append(e)
            continue
        e = e | {"date": r["after"], "off": r["after"] is None}
        if r["explicit"] and r["status"] in ("moves", "off", "stays"):
            e |= {"done": False, "source": source}
            if r["after"]:
                e |= {"kind": "order", "anchor": "", "days": None, "direction": "", "mail": False, "trigger": None}
        out.append(e)
    taken = {e["id"] for e in docket}
    for r in plan["rows"]:
        if r["status"] != "new":
            continue
        n, base = 2, r["id"]
        eid = base
        while eid in taken:
            eid, n = f"{base}-{n}", n + 1
        taken.add(eid)
        out.append({"id": eid, "name": r["name"], "key": r["key"] or f"#{eid}", "kind": "order", "date": r["after"], "source": source,
                    "anchor": "", "days": None, "direction": "", "mail": False, "trigger": None, "done": False, "off": False})
    return out
