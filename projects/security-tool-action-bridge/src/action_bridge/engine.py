"""Runs an agent's call: one proven target, one request to one console, and no success without a read-back."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field
from datetime import datetime

from . import agent, sample
from .adapters import ADAPTERS, NEAR_MISS, Request, Verb, function_map
from .consoles import ConsoleTimeout, Harrier, Otter
from .records import FIELD_NAMES, SOURCE_LABELS, from_console
from .resolve import STRONG_KEYS, Device, find, lease_at, resolve


class Refused(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status, self.message = status, message


@dataclass
class Call:
    id: str
    args: dict[str, str]
    ip: str | None
    at: datetime
    alert: str
    verb: str = "isolate_host"
    status: str = "waiting"  # waiting, unknown, accepted, in force, released
    message: str = ""
    target: str | None = None
    picked_by: str = ""
    approved: bool = False
    log: list[dict] = field(default_factory=list)


def _when(t: datetime | None) -> str | None:
    return t.strftime("%a %d %b %H:%M") if t else None


class Bridge:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.devices = {d.id: d for d in resolve([from_console(s, raw) for s, raw in sample.RAW])}
            self.consoles = {"harrier": Harrier(), "otter": Otter()}
            self.calls = {c["id"]: Call(**c) for c in sample.CALLS}
            for call in self.calls.values():
                found = self.candidates(call)
                if len(found) == 1 and not found[0].conflict:
                    call.target, call.picked_by = found[0].id, "Only one machine matches"

    def call(self, call_id: str) -> Call:
        if call_id not in self.calls:
            raise Refused(404, "No such call.")
        return self.calls[call_id]

    def candidates(self, call: Call) -> list[Device]:
        return find(list(self.devices.values()), call.args)

    # choosing the target

    def facts(self, call: Call) -> list[dict]:
        out: list[dict] = []

        def add(device: Device, kind: str, text: str, settles: bool = False) -> None:
            out.append({"id": f"F{len(out) + 1}", "device": device.id, "kind": kind, "text": text, "settles": settles})

        for d in self.candidates(call):
            seen = max((r.last_seen for r in d.records if r.last_seen), default=None)
            if seen:
                add(d, "last seen", f"last seen {_when(seen)}")
            held = lease_at(d, call.ip, call.at)
            for r in d.records:
                if r.ip:
                    until = f"until {_when(r.end)}" if r.end else "still held"
                    add(
                        d,
                        "lease at alert" if r is held else "other lease",
                        f"held {r.ip} from {_when(r.start)}, {until}",
                        settles=r is held,
                    )
        return out

    @staticmethod
    def _name(device: Device) -> str:
        owner = next((r.owner for r in device.records if r.owner), None)
        return f"{owner} ({device.id})" if owner else device.id

    def _set_target(self, call: Call, device: Device, by: str) -> None:
        if device.conflict:
            raise Refused(409, "These records carry two serials. Fix the inventory before acting on them.")
        call.target, call.picked_by, call.approved = device.id, by, False

    def _must_wait(self, call: Call) -> None:
        if call.status != "waiting":
            raise Refused(409, "This call has already been sent. Its target can no longer change.")

    def pick(self, call_id: str, device_id: str) -> None:
        with self.lock:
            call = self.call(call_id)
            self._must_wait(call)
            device = next((d for d in self.candidates(call) if d.id == device_id), None)
            if device is None:
                raise Refused(422, "That machine does not match what the agent asked for.")
            self._set_target(call, device, "A person")
            tied = lease_at(device, call.ip, call.at)
            call.message = f"Target set: {self._name(device)}." + (
                "" if tied else " No address lease ties it to the alert, so check it before you run the call."
            )

    def agent_pick(self, call_id: str) -> None:
        with self.lock:
            call = self.call(call_id)
            self._must_wait(call)
            if call.target:
                raise Refused(409, "The target is already settled.")
            facts = self.facts(call)
        prompt = (
            f"Alert: {call.alert}. Time: {_when(call.at)}. Address: {call.ip or 'not in the alert'}.\n"
            f"Call: {call.verb}({json.dumps(call.args)})\nFacts:\n"
            + "\n".join(f"{f['id']} {f['device']}: {f['text']}" for f in facts)
        )
        fact, by = agent.choose(prompt, facts)
        with self.lock:
            # The model answers outside the lock, so a reset or a second click may have moved this call on.
            if self.calls.get(call_id) is not call or call.target or call.status != "waiting":
                raise Refused(409, "This call changed while the agent was choosing.")
            if fact is None:
                call.picked_by = by
                raise self._refuse(
                    call,
                    422,
                    "No record ties the alert to one of these machines. A person must choose: press Use this machine.",
                )
            self._set_target(call, self.devices[fact["device"]], by)
            call.message = (
                f"Target set: {self._name(self.devices[fact['device']])}. "
                f"It {fact['text']}. The alert is from {_when(call.at)}."
            )

    def approve(self, call_id: str) -> None:
        with self.lock:
            call = self.call(call_id)
            if call.status != "waiting" or call.approved or not self._protected(call):
                raise Refused(409, "There is nothing to approve here.")
            call.approved = True
            call.message = f"Approved for {call.target} only. Now press Run call."

    # sending and proving

    def _protected(self, call: Call) -> str | None:
        device = self.devices.get(call.target or "")
        roles = {r.role for r in device.records if r.role} if device else set()
        return next(iter(roles & sample.PROTECTED_ROLES), None)

    def _route(self, call: Call) -> tuple[str, str, Verb] | None:
        device = self.devices.get(call.target or "")
        for r in device.records if device else []:
            if call.verb in ADAPTERS.get(r.source, {}):
                return r.source, r.id, ADAPTERS[r.source][call.verb]
        return None

    @staticmethod
    def _refuse(call: Call, status: int, message: str) -> Refused:
        call.message = message
        return Refused(status, message)

    def _request(self, call: Call, source: str, req: Request, why: str) -> dict:
        entry = {"source": SOURCE_LABELS[source], "method": req.method, "path": req.path, "body": req.body, "why": why}
        call.log.append(entry)
        try:
            entry["status"], entry["answer"] = self.consoles[source].handle(req.method, req.path, req.body)
        except ConsoleTimeout:
            entry["status"], entry["answer"] = None, "no answer in time"
            raise
        return entry["answer"]

    def _send(self, call: Call, why: str) -> None:
        source, rid, verb = self._route(call)
        try:
            self._request(call, source, verb.send(rid, f"{call.id}-{call.verb}"), why)
        except ConsoleTimeout:
            call.status = "unknown"
            raise self._refuse(
                call,
                424,
                f"{SOURCE_LABELS[source]} did not answer. The host may or may not be "
                "isolated. Read back before sending anything again.",
            ) from None
        self._prove(call)

    def _prove(self, call: Call) -> None:
        source, rid, verb = self._route(call)
        body = self._request(call, source, verb.prove(rid), "Is it in force?")
        if not verb.in_force(body):
            call.status = "accepted"
            call.message = f"{SOURCE_LABELS[source]} accepted the request, but the host has not applied it yet."
        elif call.verb == "isolate_host":
            call.status, call.message = "in force", f"Isolated. {SOURCE_LABELS[source]} confirms {verb.proof}."
        else:
            call.status, call.message = (
                "released",
                f"Back on the network. {SOURCE_LABELS[source]} confirms {verb.proof}.",
            )

    def run(self, call_id: str, fault: str = "none") -> None:
        with self.lock:
            call = self.call(call_id)
            self._must_wait(call)
            if not call.target:
                found = self.candidates(call)
                raise self._refuse(
                    call,
                    409,
                    f"Not sent. {next(iter(call.args.values()))} matches {len(found)} machines, "
                    "and the call does not say which one.",
                )
            route = self._route(call)
            if route is None:
                near = [NEAR_MISS[r.source] for r in self.devices[call.target].records if r.source in NEAR_MISS]
                raise self._refuse(
                    call,
                    422,
                    "Not sent. No connected console can isolate this host. " + " ".join(f"{n}." for n in near),
                )
            role = self._protected(call)
            if role and not call.approved:
                raise self._refuse(call, 422, f"Not sent. This is a {role}. Isolating it needs a person's approval.")
            if route[0] == "harrier":
                self.consoles["harrier"].fault = None if fault == "none" else fault
            self._send(call, "Isolate the host")

    def read_back(self, call_id: str) -> None:
        with self.lock:
            call = self.call(call_id)
            if call.status not in ("unknown", "accepted"):
                raise Refused(409, "There is no open question to read back.")
            if call.status == "unknown":
                source, rid, verb = self._route(call)
                body = self._request(
                    call, source, verb.landed(rid, f"{call.id}-{call.verb}"), "Did our request arrive?"
                )
                if not verb.did_land(body):
                    self._send(call, "It never arrived, so send it once more")
                    call.message += " The first request never arrived, so it was sent once more."
                    return
                self._prove(call)
                call.message += " The first request had arrived, so nothing was sent twice."
                return
            self._prove(call)

    def release(self, call_id: str) -> None:
        with self.lock:
            call = self.call(call_id)
            if call.status != "in force" or call.verb != "isolate_host":
                raise Refused(409, "Only an isolated host can be released.")
            call.verb = "release_host"
            self._send(call, "Release the host")

    # what the screen shows

    def _view_device(self, d: Device, call: Call) -> dict:
        rows = []
        for r in sorted(d.records, key=lambda r: list(FIELD_NAMES).index(r.source)):
            cells = {}
            for key in ("hostname", *STRONG_KEYS):
                value = getattr(r, key)
                if value is None:
                    continue
                joins = key in STRONG_KEYS and any(o is not r and getattr(o, key) == value for o in d.records)
                raw_name = (
                    "cloudInstance"
                    if r.source == "otter" and key == "hw_id" and "cloudInstance" in r.raw
                    else FIELD_NAMES[r.source][key]
                )
                cells[key] = {
                    "value": value,
                    "raw_name": raw_name,
                    "raw": r.raw[raw_name],
                    "mark": "ignored" if d.ignored.get(key) == value else "joins" if joins else "",
                }
            rows.append({"source": SOURCE_LABELS[r.source], "id": r.id, "cells": cells})
        return {
            "id": d.id,
            "conflict": d.conflict,
            "rows": rows,
            "owner": next((r.owner for r in d.records if r.owner), None),
            "role": next((r.role for r in d.records if r.role), None),
            "names": sorted({r.hostname.upper() for r in d.records if r.hostname}),
            "facts": [f for f in self.facts(call) if f["device"] == d.id],
        }

    def _name_match_guess(self, call: Call) -> dict | None:
        """What a lookup by the agent's argument alone would hit: the console record seen last."""
        hits = [(r.last_seen, r, d) for d in self.candidates(call) for r in d.records if r.source in ADAPTERS]
        if len(hits) < 2:
            return None
        _, r, d = max(hits, key=lambda h: h[0])
        return {"device": d.id, "record": r.id, "owner": next((x.owner for x in d.records if x.owner), None)}

    def view_call(self, call_id: str) -> dict:
        with self.lock:
            call = self.call(call_id)
            route, protected = self._route(call), self._protected(call)
            plan = None
            if route:
                source, rid, verb = route
                req = verb.send(rid, f"{call.id}-{call.verb}")
                plan = {
                    "source": SOURCE_LABELS[source],
                    "method": req.method,
                    "path": req.path,
                    "body": req.body,
                    "says_ok": verb.says_ok,
                    "proof": verb.proof,
                    "can_time_out": source == "harrier",
                }
            return {
                "id": call.id,
                "verb": call.verb,
                "args": call.args,
                "alert": call.alert,
                "ip": call.ip,
                "at": _when(call.at),
                "status": call.status,
                "message": call.message,
                "target": call.target,
                "picked_by": call.picked_by,
                "approved": call.approved,
                "protected": protected,
                "plan": plan,
                "log": list(call.log),
                "facts": self.facts(call),
                "name_match_guess": self._name_match_guess(call),
                "devices": [self._view_device(d, call) for d in self.candidates(call)],
            }

    def view(self) -> dict:
        with self.lock:
            rows = [{**row, "source": SOURCE_LABELS[row["source"]]} for row in function_map()]
            return {"now": _when(sample.NOW), "calls": [self.view_call(c) for c in self.calls], "function_map": rows}
