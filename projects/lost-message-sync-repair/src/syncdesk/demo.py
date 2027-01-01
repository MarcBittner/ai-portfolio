"""What the page's buttons do: one visitor's copy of the data, and a network that fails on request."""

import secrets
import threading
from collections import OrderedDict
from datetime import date, timedelta

from . import mapping, seed
from .clients import Unreachable, call
from .connector import Refused

FAULTS = ("lost", "twice", "order", "both_same", "both_other")
MAX_VISITS = 200


class Demo:
    def __init__(self, connector, tracker_url, old_url, member_key, clerk_key):
        self.connector = connector
        self.urls = {"tracker": tracker_url, "old": old_url}
        self.member = type(connector.tracker)(tracker_url, member_key)
        self.clerk = type(connector.old)(old_url, clerk_key)
        self.hooks = ""  # set once the public port is known
        self.visits = OrderedDict()  # visit -> {"lock", "compare"}
        self.lock = threading.Lock()

    def visit(self, visit):
        with self.lock:
            if visit in self.visits:
                self.visits.move_to_end(visit)
                return self.visits[visit]
            while len(self.visits) >= MAX_VISITS:
                self.drop(next(iter(self.visits)))
            made = self.connector.new_secrets(visit)
            for side, url in self.urls.items():
                call("PUT", f"{url}/_demo/{visit}", {"secret": made[side], "jobs": seed.jobs()})
            self.connector.link(visit)
            self.visits[visit] = {"lock": threading.Lock(), "compare": None}
            return self.visits[visit]

    def drop(self, visit):
        self.visits.pop(visit, None)
        self.connector.forget(visit)
        for url in self.urls.values():
            call("DELETE", f"{url}/_demo/{visit}")

    def reset(self, visit):
        with self.lock:
            self.drop(visit)

    # --- the network between the systems and the connector -------------------

    def messages(self, side, visit, copies=1):
        return call("GET", f"{self.urls[side]}/_demo/{visit}/messages?copies={copies}")

    def deliver(self, side, visit, message):
        try:
            call("POST", f"{self.hooks}/hooks/{side}/{visit}", message["body"].encode(), message["headers"])
        except Unreachable:
            pass  # the sender would try again later; the connector has logged why

    def drain(self, visit):
        """Deliver whatever the connector's own writes made the two systems send."""
        while batch := [(side, events) for side in self.urls for events in self.messages(side, visit)]:
            for side, events in batch:
                for message in events:
                    self.deliver(side, visit, message)

    # --- the visitor's change ------------------------------------------------

    def change(self, visit, job, field, value, fault):
        self.check(field, value, fault)
        item_id = self.connector.item_id(visit, job)
        try:
            current = mapping.from_item(self.member.get(visit, item_id))
            if current[field] == value:
                raise Refused(422, "That is already the value in the new tracker. Pick another one.")
            if fault == "order":
                self.member.patch(visit, item_id, mapping.to_item({field: other_value(field, current[field], value)}))
            self.member.patch(visit, item_id, mapping.to_item({field: value}))
            if fault.startswith("both"):
                legacy = mapping.from_ticket(self.clerk.get(visit, job))
                name = field if fault == "both_same" else ("status" if field == "priority" else "priority")
                theirs = other_value(name, legacy[name], value if name == field else current[name])
                self.clerk.post(visit, job, mapping.to_ticket({name: theirs}))
        except Unreachable as err:
            raise Refused(424, f"One side {err}. Try again.") from err
        sent = [events for events in self.messages("tracker", visit, 2 if fault == "twice" else 1)]
        if fault == "order":
            sent.reverse()
        theirs = self.messages("old", visit)
        if fault != "lost":
            for events in sent:
                for message in events:
                    self.deliver("tracker", visit, message)
            for events in theirs:
                for message in events:
                    self.deliver("old", visit, message)
        self.drain(visit)

    def check(self, field, value, fault):
        if fault not in FAULTS:
            raise Refused(422, f"What goes wrong must be one of: {', '.join(FAULTS)}.")
        if field not in mapping.LABELS or not isinstance(value, str):
            raise Refused(422, "Pick a field: title, priority, status or due date.")
        if field == "title":
            if not value.strip() or len(value) > mapping.TITLE_LIMIT or not value.isprintable():
                raise Refused(422, f"A title needs 1 to {mapping.TITLE_LIMIT} characters on one line.")
        elif field == "due":
            try:
                ok = date(2000, 1, 1) <= date.fromisoformat(value) <= date(2099, 12, 31) and len(value) == 10
            except ValueError:
                ok = False
            if not ok:
                raise Refused(422, "Pick a due date between 2000 and 2099.")
        else:
            allowed = mapping.PRIORITIES if field == "priority" else mapping.STATUSES
            if value not in allowed:
                raise Refused(422, f"{mapping.LABELS[field]} must be one of: {', '.join(allowed)}.")


def other_value(field, current, avoid):
    """A value that differs from both, for the change the visitor did not make."""
    if field == "title":
        return f"{current[:60].removesuffix(' (edited)')} (edited)" if current != avoid else f"{secrets.token_hex(3)}"
    if field == "due":
        day = date.fromisoformat(current) + timedelta(days=7)
        return (day + timedelta(days=7) if day.isoformat() == avoid else day).isoformat()
    options = mapping.PRIORITIES[:4] if field == "priority" else mapping.STATUSES[:4]
    return next(o for o in options if o not in (current, avoid))
