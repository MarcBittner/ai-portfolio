"""One visitor's office: files, runs, requests, the pause switch and the hash-chained log."""
import copy
import hashlib
import json
import threading
import time
from datetime import date

from . import rules
from .data import APPLICATIONS

LAPSE_SECONDS = 2 * 60 * 60
SUPERVISOR = "Dana Reyes, permit supervisor"
SCOPES = {"read_application": "applications:read:own", "search_code": "code:read", "quote_fee": "fees:compute",
          "propose_extension": "requests:propose:own", "draft_reply": "replies:draft"}


class Refused(Exception):
    pass


def seal(values: dict) -> str:
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


class Visit:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.lock = threading.RLock()
        self.applications = copy.deepcopy(APPLICATIONS)
        self.scopes = set(SCOPES.values())
        self.paused = False
        self.runs: list[dict] = []
        self.actions: list[dict] = []
        self.log: list[dict] = []
        self.head = (0, "")  # kept apart from the log, so that lines cut off the end are noticed

    # audit log
    def record(self, actor: str, tool: str, values: dict, source: str, decision: str) -> None:
        with self.lock:
            line = {"n": len(self.log) + 1, "at": self.clock(), "actor": actor, "tool": tool,
                    "values": json.loads(json.dumps(values, default=str)), "source": source, "decision": decision,
                    "prev": self.head[1]}
            line["hash"] = seal(line)
            self.log.append(line)
            self.head = (len(self.log), line["hash"])

    def verify(self) -> dict:
        with self.lock:
            prev = ""
            for n, line in enumerate(self.log, 1):
                body = {k: v for k, v in line.items() if k != "hash"}
                if line["n"] != n or line["prev"] != prev or seal(body) != line["hash"]:
                    return {"ok": False, "line": n, "lines": len(self.log)}
                prev = line["hash"]
            if self.head != (len(self.log), prev):
                return {"ok": False, "line": len(self.log) + 1, "lines": len(self.log)}
            return {"ok": True, "lines": len(self.log)}

    def edit_by_hand(self) -> int:
        """Change a stored line without resealing it, as someone with access to the store could."""
        with self.lock:
            if not self.log:
                raise Refused("The log is empty, so there is no line to edit.")
            line = next((x for x in self.log if x["tool"] in ("propose_extension", "approve")), self.log[-1])
            line["decision"] = "approved by nobody (edited by hand)"
            return line["n"]

    # requests that need a signature
    def propose(self, run: dict, values: dict) -> dict:
        for old in self.actions:
            if old["values"]["number"] == values["number"] and old["status"] in ("waiting", "held"):
                self._close(old, "replaced", "A newer request took its place.")
        d = date.fromisoformat(values["new_expiry"])
        action = {"id": len(self.actions) + 1, "run": run["id"], "status": "waiting", "why": "",
                  "title": f"Extend permit {values['number']} to {rules.day(d)} and charge ${values['fee']}",
                  "values": values, "seal": seal(values), "created": self.clock()}
        self.actions.append(action)
        return action

    def _close(self, action: dict, status: str, why: str) -> None:
        action["status"], action["why"] = status, why

    def _action(self, action_id: int) -> dict:
        for a in self.actions:
            if a["id"] == action_id:
                return a
        raise Refused("There is no such request.")

    def _open(self, a: dict, verb: str) -> None:
        if self.paused:
            raise Refused(f"The assistant is paused, so nothing can be {verb}. Resume it first.")
        if a["status"] != "waiting":
            reasons = {"done": "This request was already signed and carried out.",
                       "held": "This request is held by the pause. Restart it to read the file again.",
                       "refused": "This request was already refused."}
            raise Refused(reasons.get(a["status"], a["why"]))

    def approve(self, action_id: int, shown_seal: str) -> dict:
        with self.lock:
            a = self._action(action_id)
            try:
                self._open(a, "signed")
                if self.clock() - a["created"] > LAPSE_SECONDS:
                    self._close(a, "lapsed", "This request lapsed after two hours without a signature.")
                    raise Refused(a["why"])
                if shown_seal != a["seal"] or seal(a["values"]) != a["seal"]:
                    self._close(a, "voided", "A value changed after the request was made, so it cannot be signed.")
                    raise Refused(a["why"])
                app = self.applications[a["values"]["number"]]
                if rules.extension(app)[0] != a["values"]:
                    self._close(a, "voided", "The file has changed since the request was made, so it cannot be signed.")
                    raise Refused(a["why"])
            except Refused as e:
                self.record(SUPERVISOR, "approve", a["values"], "signature", f"refused: {e}")
                raise
            self._write(a, app)
            return a

    def _write(self, a: dict, app: dict) -> None:
        with self.lock:
            if self.paused:
                raise Refused("The assistant is paused, so nothing can be written.")
            app["expires"] = date.fromisoformat(a["values"]["new_expiry"])
            app["extensions_used"] += 1
            app["balance_due"] += a["values"]["fee"]
            self._close(a, "done", "")
            self.record(SUPERVISOR, "approve", a["values"], "signature", "approved and carried out once")

    def refuse(self, action_id: int, reason: str) -> dict:
        reason = " ".join(reason.split())
        with self.lock:
            a = self._action(action_id)
            self._open(a, "decided")
            if not reason:
                raise Refused("Give a reason, so the resident can be told why.")
            if len(reason) > 200:
                raise Refused("Keep the reason under 200 characters.")
            self._close(a, "refused", reason)
            self.record(SUPERVISOR, "refuse", a["values"] | {"reason": reason}, "signature", "refused")
            return a

    # the stop, which no tool can reach
    def pause(self) -> None:
        with self.lock:
            if self.paused:
                return
            self.paused = True
            for r in self.runs:
                if r["status"] == "running":
                    r["status"] = "stopped"
            for a in self.actions:
                if a["status"] == "waiting":
                    self._close(a, "held", "Held by the pause.")
            self.record(SUPERVISOR, "pause", {}, "switch", "assistant paused")

    def resume(self) -> None:
        with self.lock:
            if not self.paused:
                return
            self.paused = False
            self.record(SUPERVISOR, "resume", {}, "switch", "assistant resumed; nothing restarts by itself")
