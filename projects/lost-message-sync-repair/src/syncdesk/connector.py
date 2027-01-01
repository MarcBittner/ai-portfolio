"""The connector: checks each message, does its work once, and repairs what no message told it."""

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading

from . import mapping, rules
from .clients import Unreachable
from .standins import CONNECTOR_ID, CONNECTOR_NAME, MEMBER_ID

LOG_LIMIT = 100
NAMES = {"tracker": "new tracker", "old": "old system"}
PEOPLE = {MEMBER_ID: "a team member", CONNECTOR_ID: "the connector", CONNECTOR_NAME: "the connector",
          "clerk": "a clerk", "import": "the first import"}
SIGNATURE_HEADERS = {"tracker": "X-Plane-Signature", "old": "X-Desk-Signature"}

SCHEMA = """
create table secret (visit text, side text, value text, primary key (visit, side));
create table link (visit text, job text, item text, ref text, primary key (visit, job));
create table agreed (visit text, job text, vals text, primary key (visit, job));
create table seen (visit text, side text, event text, primary key (visit, side, event));
create table stamp (visit text, job text, side text, at text, primary key (visit, job, side));
create table held (visit text, job text, field text, tracker text, old text, primary key (visit, job, field));
create table log (id integer primary key, visit text, kind text, arrived text, did text, why text, who text);
"""


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def show(field, value):
    return f"“{value}”" if field == "title" else value


def changes(values):
    return ", ".join(f"{mapping.LABELS[k].lower()} = {show(k, v)}" for k, v in values.items())


def counted(n):
    return f"{n} job differs" if n == 1 else f"{n} jobs differ"


def authors(item, ticket, result):
    """On whose authority the connector acted."""
    names = []
    if result.to_old or result.conflicts:
        names.append(f"{PEOPLE.get(item['updated_by_id'], 'someone')} in the new tracker")
    if result.to_tracker or result.conflicts:
        names.append(f"{PEOPLE.get(ticket['changed_by'], 'someone')} in the old system")
    return f"the connector, for a change by {' and '.join(names)}"


class Connector:
    def __init__(self, tracker, old):
        self.tracker, self.old = tracker, old
        self.db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        self.db.executescript(SCHEMA)
        self.lock = threading.RLock()

    def run(self, sql, *args):
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def one(self, sql, *args):
        rows = self.run(sql, *args)
        return rows[0][0] if rows else None

    def log(self, visit, kind, arrived, did, why, who):
        self.run("insert into log (visit, kind, arrived, did, why, who) values (?,?,?,?,?,?)",
                 visit, kind, arrived, did, why, who)
        self.run("delete from log where visit=? and id not in "
                 "(select id from log where visit=? order by id desc limit ?)", visit, visit, LOG_LIMIT)

    # --- set-up -------------------------------------------------------------

    def new_secrets(self, visit):
        made = {"tracker": "plane_wh_" + secrets.token_hex(16), "old": secrets.token_hex(16)}
        for side, value in made.items():
            self.run("insert or replace into secret values (?,?,?)", visit, side, value)
        return made

    def secret(self, visit, side):
        return self.one("select value from secret where visit=? and side=?", visit, side)

    def link(self, visit):
        """The first read: pairs items by external_id and notes what both sides agree on."""
        for item in self.tracker.all(visit):
            job = item["external_id"]
            self.run("insert into link values (?,?,?,?)", visit, job, item["id"], item["identifier"])
            self.run("insert into agreed values (?,?,?)", visit, job, json.dumps(mapping.from_item(item)))

    def forget(self, visit):
        for table in ("secret", "link", "agreed", "seen", "stamp", "held", "log"):
            self.run(f"delete from {table} where visit=?", visit)

    # --- reading ------------------------------------------------------------

    def jobs(self, visit):
        rows = self.run("select l.job, l.ref, a.vals from link l join agreed a using (visit, job) "
                        "where l.visit=? order by l.job", visit)
        return [{"key": job, "ref": ref, "title": json.loads(vals)["title"]} for job, ref, vals in rows]

    def item_id(self, visit, job):
        return self.one("select item from link where visit=? and job=?", visit, job)

    def ref(self, visit, job):
        return self.one("select ref from link where visit=? and job=?", visit, job)

    def held(self, visit, job=None):
        rows = self.run("select job, field, tracker, old from held where visit=? order by job, field", visit)
        return [{"job": j, "field": f, "label": mapping.LABELS[f], "tracker": t, "old": o}
                for j, f, t, o in rows if job in (None, j)]

    def lines(self, visit):
        rows = self.run("select id, kind, arrived, did, why, who from log where visit=? order by id", visit)
        return [dict(zip(("n", "kind", "arrived", "did", "why", "by"), (n, *row[1:])))
                for n, row in enumerate(rows, 1)]

    # --- the rule -----------------------------------------------------------

    def stamp(self, visit, job, side, at):
        self.run("insert into stamp values (?,?,?,?) on conflict (visit, job, side) "
                 "do update set at=excluded.at where excluded.at > at", visit, job, side, at)

    def read(self, visit, job):
        item = self.tracker.get(visit, self.item_id(visit, job))
        ticket = self.old.get(visit, job)
        return item, ticket

    def apply(self, visit, job, item, ticket):
        """Merge one pair and write what can be written. Returns the merge and who changed which side."""
        agreed = json.loads(self.one("select vals from agreed where visit=? and job=?", visit, job))
        tracker, old = mapping.from_item(item), mapping.from_ticket(ticket)
        result = rules.merge(agreed, tracker, old)
        if result.to_old:
            self.old.post(visit, job, mapping.to_ticket(result.to_old))
            result.agreed |= result.to_old
            self.keep(visit, job, result.agreed)
        if result.to_tracker:
            self.tracker.patch(visit, item["id"], mapping.to_item(result.to_tracker))
            result.agreed |= result.to_tracker
        self.keep(visit, job, result.agreed)
        self.stamp(visit, job, "tracker", item["updated_at"])
        self.stamp(visit, job, "old", ticket["changed_at"])
        open_now = {f for (f,) in self.run("select field from held where visit=? and job=?", visit, job)}
        for name in open_now - set(result.conflicts):
            self.run("delete from held where visit=? and job=? and field=?", visit, job, name)
        for name, (new, legacy) in result.conflicts.items():
            self.run("insert or replace into held values (?,?,?,?,?)", visit, job, name, new, legacy)
        result.new_conflicts = set(result.conflicts) - open_now
        return result

    def keep(self, visit, job, agreed):
        self.run("update agreed set vals=? where visit=? and job=?", json.dumps(agreed), visit, job)

    def did(self, visit, job, result):
        """What one merge did, in words, with the reason and the kind of log line."""
        ref, parts, why = self.ref(visit, job), [], []
        if result.to_old:
            parts.append(f"wrote {changes(result.to_old)} to {job} in the old system")
            why.append("only the new tracker had changed it since the two last agreed")
        if result.to_tracker:
            parts.append(f"wrote {changes(result.to_tracker)} to {ref} in the new tracker")
            why.append("only the old system had changed it since the two last agreed")
        if result.to_old and result.to_tracker:
            why = ["different fields changed on each side, so both are kept"]
        for name, (new, legacy) in result.conflicts.items():
            parts.append(f"held {mapping.LABELS[name].lower()}: new tracker says {show(name, new)}, "
                         f"old system says {show(name, legacy)}")
            why.append("both sides changed the same field, so a person decides")
        if not parts:
            return "nothing", "nothing", "both sides already agree"
        kind = "conflict" if result.conflicts else "applied"
        return kind, "; ".join(parts), "; ".join(why)

    # --- messages -----------------------------------------------------------

    def receive(self, visit, side, raw: bytes, signature: str) -> int:
        """Handle one webhook delivery and return the HTTP status to answer."""
        with self.lock:
            return self._receive(visit, side, raw, signature)

    def _receive(self, visit, side, raw, signature):
        secret = self.secret(visit, side)
        if not secret:
            return 404
        expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected.encode(), signature.encode()):
            self.log(visit, "rejected", f"a message claiming to be from the {NAMES[side]}", "nothing, answered 401",
                     "the signature does not match the message bytes", "unknown sender")
            return 401
        message = json.loads(raw)
        if side == "tracker":
            if message.get("event") != "workitem.updated":
                return 200
            event, data, job = message["event_id"], message["data"], message["data"]["external_id"]
            actor, at = data["updated_by_id"], data["updated_at"]
            before = message["previous_attributes"]
            fields = [f for f, key in (("title", "name"), ("priority", "priority"), ("status", "state_id"),
                                       ("due", "target_date")) if key in before]
            now = mapping.from_item(data)
        else:
            event, data, job = message["notice_id"], message["ticket"], message["ticket"]["number"]
            actor, at = data["changed_by"], data["changed_at"]
            fields = [f for f, key in (("title", "subject"), ("priority", "urgency"), ("status", "stage"),
                                       ("due", "due")) if key in message["before"]]
            now = mapping.from_ticket(data)
        if not self.item_id(visit, job):
            return 200
        name = self.ref(visit, job) if side == "tracker" else job
        arrived = (f"signed message from the {NAMES[side]}: {name} now has "
                   f"{changes({f: now[f] for f in fields})}")
        who = (f"{PEOPLE.get(actor, actor)} in the {NAMES[side]}"
               if actor not in (CONNECTOR_ID, CONNECTOR_NAME) else "the connector itself")
        if self.one("select 1 from seen where visit=? and side=? and event=?", visit, side, event):
            self.log(visit, "duplicate", arrived, "nothing, answered 200",
                     "the same event had already been handled, so this is a repeat", who)
            return 200
        last = self.one("select at from stamp where visit=? and job=? and side=?", visit, job, side)
        if actor in (CONNECTOR_ID, CONNECTOR_NAME):
            self.stamp(visit, job, side, at)
            self.log(visit, "own", arrived, "nothing, not sent on",
                     "this is the connector's own write coming back; sending it on would loop", who)
        elif last and at <= last:
            self.log(visit, "stale", arrived, "nothing, answered 200",
                     "it is no newer than what the connector has already read for this job", who)
        else:
            try:
                item, ticket = self.read(visit, job)
                result = self.apply(visit, job, item, ticket)
            except Unreachable as err:
                self.log(visit, "failed", arrived, "nothing marked as done, answered 503 so it is sent again",
                         f"one side {err}", who)
                return 503
            kind, did, why = self.did(visit, job, result)
            # A merge that also used the other side's change is on that author's authority too.
            if result.conflicts or (result.to_tracker if side == "tracker" else result.to_old):
                who = authors(item, ticket, result)
            self.log(visit, kind, arrived, did, why, who)
        self.run("insert into seen values (?,?,?)", visit, side, event)
        return 200

    # --- the repair, without any message -------------------------------------

    def compare(self, visit):
        with self.lock:
            pressed = "you pressed Compare both sides"
            try:
                items = {i["external_id"]: i for i in self.tracker.all(visit)}
                tickets = {t["number"]: t for t in self.old.all(visit)}
            except Unreachable as err:
                self.log(visit, "failed", pressed, "nothing", f"one side {err}", "you")
                raise Refused(424, f"One side {err}. Nothing was changed. Try again.") from err
            jobs = sorted(items.keys() & tickets.keys())
            differed = [j for j in jobs if mapping.from_item(items[j]) != mapping.from_ticket(tickets[j])]
            counts = {"tracker": len(items), "old": len(tickets), "pairs": len(jobs),
                      "differed": len(differed), "repaired": 0, "waiting": 0}
            self.log(visit, "compare", pressed,
                     f"read {counts['tracker']} jobs in the new tracker and {counts['old']} in the old system, {counted(counts['differed'])}",
                     "no message is needed: both lists are read through their APIs", "you")
            for job in differed:
                item, ticket = items[job], tickets[job]
                result = self.apply(visit, job, item, ticket)
                counts["waiting" if result.conflicts else "repaired"] += 1
                if result.conflicts and not (result.to_old or result.to_tracker or result.new_conflicts):
                    continue
                kind, did, why = self.did(visit, job, result)
                self.log(visit, "repaired" if kind == "applied" else kind,
                         f"nothing arrived for this: the comparison found {job} different", did, why,
                         authors(item, ticket, result))
            return counts

    # --- a person decides -----------------------------------------------------

    def decide(self, visit, job, field, keep, seen_tracker, seen_old):
        with self.lock:
            if not self.one("select 1 from held where visit=? and job=? and field=?", visit, job, field):
                raise Refused(409, "Nothing is waiting for that decision any more.")
            try:
                item, ticket = self.read(visit, job)
                tracker, old = mapping.from_item(item), mapping.from_ticket(ticket)
                if (tracker[field], old[field]) != (seen_tracker, seen_old):
                    self.apply(visit, job, item, ticket)
                    raise Refused(409, "The values changed since you looked. Nothing was written. "
                                       "Decide again with the values shown now.")
                value = {"tracker": tracker, "old": old}[keep][field]
                if keep == "tracker":
                    self.old.post(visit, job, mapping.to_ticket({field: value}))
                else:
                    self.tracker.patch(visit, item["id"], mapping.to_item({field: value}))
            except Unreachable as err:
                raise Refused(424, f"One side {err}. Nothing is marked as decided. Try again.") from err
            agreed = json.loads(self.one("select vals from agreed where visit=? and job=?", visit, job))
            self.keep(visit, job, agreed | {field: value})
            self.run("delete from held where visit=? and job=? and field=?", visit, job, field)
            other = "old" if keep == "tracker" else "tracker"
            self.log(visit, "decided", f"your decision on {job}, {mapping.LABELS[field].lower()}",
                     f"wrote {changes({field: value})} to {self.ref(visit, job) if other == 'tracker' else job} in the {NAMES[other]}",
                     f"you chose to keep the value of the {NAMES[keep]}", "you")
