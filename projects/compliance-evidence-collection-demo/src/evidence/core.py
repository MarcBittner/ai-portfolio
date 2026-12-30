"""Collect, keep only allowed fields, judge each control, keep one ticket per failing control."""
import hashlib
import json

from . import sources
from .sources import RateLimited, Unauthorized, Unavailable

ALLOWED = {"identity": ("id", "mfa", "globalAdmin", "idleDays", "enabled"),
           "endpoint": ("id", "sensor", "prevention"), "pam": ("id", "recorded")}

CONTROLS = {
    "3.5.3": ("identity", "Multifactor sign-in", "users without a second factor",
              lambda rows: [r["id"] for r in rows if r["enabled"] and not r["mfa"]]),
    "3.1.5": ("identity", "Least privilege", "global admins (at most 2 allowed)",
              lambda rows: a if len(a := [r["id"] for r in rows if r["enabled"] and r["globalAdmin"]]) > 2 else []),
    "3.1.1": ("identity", "Only authorised accounts", "accounts enabled but idle over 90 days",
              lambda rows: [r["id"] for r in rows if r["enabled"] and r["idleDays"] > 90]),
    "3.14.2": ("endpoint", "Malicious code protection", "devices without sensor and blocking",
               lambda rows: [r["id"] for r in rows if not (r["sensor"] and r["prevention"])]),
    "3.3.1": ("pam", "Audit records", "admin sessions not recorded",
              lambda rows: [r["id"] for r in rows if not r["recorded"]]),
}

MAX_ACTIONS = 60
MAX_TRIES = 3


class Clock:
    def __init__(self):
        self.seconds = 0


class Desk:
    def __init__(self):
        self.world = sources.fresh_world()
        self.clock = Clock()
        self.day = 0
        self.outage = False
        self.evidence = {}
        self.tickets = []
        self.log = []
        self.alerts = []
        self.stats = {}

    def pull(self, vendor, tenant):
        rows, cursor, tries = [], 0, 0
        token = vendor.login(tenant)
        while cursor is not None:
            try:
                body = vendor.page(token, tenant, cursor)
            except Unauthorized:
                token = vendor.login(tenant)
                self.stats["tokens renewed"] += 1
                continue
            except RateLimited as e:
                self.clock.seconds += e.retry_after
                self.stats["rate limit waits"] += 1
                continue
            except Unavailable:
                tries += 1
                if tries >= MAX_TRIES:
                    return None
                self.clock.seconds += 2 ** tries
                continue
            rows += body["value"]
            cursor = body["next"]
            self.stats["pages"] += 1
        return rows

    def collect(self):
        self.day += 1
        self.alerts = []
        self.stats = {"pages": 0, "tokens renewed": 0, "rate limit waits": 0, "fields dropped": 0,
                      "new versions": 0, "unchanged": 0}
        if self.day == 3:
            self.world["cedar"]["identity"].append(sources._user("parker", mfa=False, idle=0))
        for source in sources.SOURCES:
            vendor = sources.Vendor(self.world, source, self.clock, down=self.outage and source == "endpoint")
            for tenant in self.world:
                raw = self.pull(vendor, tenant)
                if raw is None:
                    self.alerts.append(f"{sources.SOURCES[source]}: no answer for {self.world[tenant]['name']} "
                                       f"after {MAX_TRIES} tries. Its evidence is now marked stale.")
                    continue
                rows = [{k: r[k] for k in ALLOWED[source]} for r in raw]
                self.stats["fields dropped"] += sum(len(r) for r in raw) - sum(len(r) for r in rows)
                for control, spec in CONTROLS.items():
                    if spec[0] == source:
                        self.judge(tenant, control, rows)
        self.note(f"Day {self.day}: collection run, {self.stats['new versions']} new evidence versions, "
                  f"{self.stats['unchanged']} unchanged.")

    def judge(self, tenant, control, rows):
        source, _, what, test = CONTROLS[control]
        findings = test(rows)
        digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:12]
        history = self.evidence.setdefault((tenant, control), [])
        if history and history[-1]["digest"] == digest:
            history[-1]["last_day"] = self.day
            self.stats["unchanged"] += 1
        else:
            history.append({"version": len(history) + 1, "digest": digest, "first_day": self.day,
                            "last_day": self.day, "passes": not findings, "findings": findings, "records": rows})
            self.stats["new versions"] += 1
        self.sync_ticket(tenant, control, findings)

    def sync_ticket(self, tenant, control, findings):
        ticket = next((t for t in self.tickets if (t["tenant"], t["control"]) == (tenant, control)), None)
        name = self.world[tenant]["name"]
        if findings and ticket is None:
            ticket = {"id": f"T-{101 + len(self.tickets)}", "tenant": tenant, "control": control,
                      "state": "open", "fixed": False, "findings": findings}
            self.tickets.append(ticket)
            self.note(f"{ticket['id']} opened for {name}, {control}.")
        elif findings:
            if ticket["state"] != "open":
                self.note(f"{ticket['id']} reopened: {name} still fails {control}.")
            ticket.update(state="open", fixed=False, findings=findings)
        elif ticket and ticket["state"] != "resolved":
            ticket.update(state="resolved", findings=[])
            self.note(f"{ticket['id']} closed by new evidence for {name}, {control}.")

    def fix(self, ticket):
        rows = self.world[ticket["tenant"]]
        bad = set(ticket["findings"])
        control = ticket["control"]
        for r in rows[CONTROLS[control][0]]:
            if r["id"] not in bad:
                continue
            if control == "3.5.3":
                r["mfa"] = True
            elif control == "3.1.5":
                r["globalAdmin"] = r["id"] == sorted(bad)[0]
            elif control == "3.1.1":
                r["enabled"] = False
            elif control == "3.14.2":
                r["sensor"] = r["prevention"] = True
            else:
                r["recorded"] = True

    def note(self, text):
        self.log.append(text)

    def apply(self, action):
        kind = action["type"]
        if kind == "collect":
            self.collect()
        elif kind == "outage":
            self.outage = not self.outage
            self.note("Endpoint tool " + ("stopped answering (simulated)." if self.outage else "answers again."))
        else:
            ticket = next((t for t in self.tickets if t["id"] == action.get("ticket") and t["state"] == "open"), None)
            if ticket is None:
                return
            if kind == "fix":
                self.fix(ticket)
                ticket["fixed"] = True
                self.note(f"{ticket['id']}: technician made the fix. It stays open until evidence shows it.")
            elif kind == "close":
                ticket["state"] = "closed by hand"
                self.note(f"{ticket['id']} closed by hand in the service desk.")

    def status(self, tenant, control):
        history = self.evidence.get((tenant, control))
        if not history:
            return "no evidence"
        if history[-1]["last_day"] < self.day:
            return "stale"
        return "met" if history[-1]["passes"] else "not met"

    def view(self):
        matrix = []
        for control, (source, title, what, _) in CONTROLS.items():
            cells = {}
            for tenant in self.world:
                history = self.evidence.get((tenant, control))
                latest = history[-1] if history else None
                cells[tenant] = {"status": self.status(tenant, control),
                                 "findings": latest["findings"] if latest else [],
                                 "day": latest["last_day"] if latest else None,
                                 "version": latest["version"] if latest else None,
                                 "digest": latest["digest"] if latest else None}
            matrix.append({"control": control, "title": title, "source": sources.SOURCES[source],
                           "what": what, "cells": cells})
        return {"day": self.day, "outage": self.outage, "tenants": {k: v["name"] for k, v in self.world.items()},
                "matrix": matrix, "tickets": self.tickets, "alerts": self.alerts, "stats": self.stats,
                "log": self.log[::-1]}

    def pack(self, tenant):
        controls = [{"control": c, "title": spec[1], "status": self.status(tenant, c),
                     "source": sources.SOURCES[spec[0]], "versions": self.evidence.get((tenant, c), [])}
                    for c, spec in CONTROLS.items()]
        return {"tenant": self.world[tenant]["name"], "made_up_data": True, "framework": "NIST SP 800-171 Rev. 2",
                "as_of_day": self.day, "controls": controls}


def replay(actions):
    desk = Desk()
    for action in actions[:MAX_ACTIONS]:
        desk.apply(action)
    return desk
