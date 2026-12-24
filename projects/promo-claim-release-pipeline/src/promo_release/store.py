"""One visitor's workspace, in memory: claims, pieces, delivered records and a hash-chained log."""
import copy
import hashlib
import json
import threading
import time
from collections import OrderedDict

from . import connectors
from .checks import check
from .data import CHANNELS, CLAIMS, ROLES, SAFETY, WRITER_DRAFT


class Refused(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


class Workspace:
    def __init__(self):
        self.lock = threading.RLock()
        self.claims = {c["id"]: copy.deepcopy(c) for c in CLAIMS}
        self.pieces: OrderedDict[str, dict] = OrderedDict()
        self.records = {t: {} for t in connectors.TARGETS}
        self.log: list[dict] = []
        self.seen_events: set[str] = set()
        self.model_calls = 0
        self.counter = 0
        self.add(copy.deepcopy(WRITER_DRAFT) | {"safety": SAFETY, "author": "agency writer (sample)", "note": "", "retrieved": []})

    def record(self, actor: str, action: str, detail: str):
        entry = {"n": len(self.log) + 1, "at": time.strftime("%H:%M:%S", time.gmtime()), "actor": actor, "action": action, "detail": detail,
                 "prev": self.log[-1]["hash"] if self.log else "0" * 16}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:16]
        self.log.append(entry)

    def log_intact(self) -> bool:
        prev = "0" * 16
        for e in self.log:
            body = {k: v for k, v in e.items() if k != "hash"}
            if e["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16] != e["hash"]:
                return False
            prev = e["hash"]
        return True

    def add(self, fields: dict) -> dict:
        if len(self.pieces) >= 20:
            raise Refused("This demo workspace holds 20 pieces. Press Reset to start over.")
        self.counter += 1
        piece = {"id": f"P-{self.counter:03d}", "version": 1, "status": "in review", "signoffs": {}, "deliveries": [], **fields}
        self.pieces[piece["id"]] = piece
        self.record(piece["author"], "drafted", f"{piece['id']} for {CHANNELS[piece['channel']]['label']}")
        return piece

    def get(self, piece_id: str) -> dict:
        if piece_id not in self.pieces:
            raise Refused("No such piece.", 404)
        return self.pieces[piece_id]

    def view(self, piece: dict) -> dict:
        return piece | {"findings": check(piece, self.claims) if piece["status"] == "in review" else []}

    def _open(self, piece_id: str) -> dict:
        piece = self.get(piece_id)
        if piece["status"] != "in review":
            raise Refused(f"{piece_id} is {piece['status']}; it can no longer be changed.")
        return piece

    def edit(self, piece_id: str, subject: str, lines: list[dict]) -> dict:
        piece = self._open(piece_id)
        piece["subject"], piece["lines"] = subject, lines
        piece["version"] += 1
        had = len(piece["signoffs"])
        piece["signoffs"] = {}
        self.record("editor", "edited", f"{piece_id} is now version {piece['version']}" + (f"; {had} sign-off(s) cleared" if had else ""))
        return piece

    def sign(self, piece_id: str, role: str, version: int) -> dict:
        piece = self._open(piece_id)
        if role not in ROLES:
            raise Refused("Unknown reviewer role.", 422)
        if version != piece["version"]:
            raise Refused("The piece changed since you read it. Read the new version and sign that.")
        blocking = check(piece, self.claims)
        if blocking:
            raise Refused(f"{len(blocking)} finding(s) still block this piece.")
        piece["signoffs"][role] = version
        self.record(f"{role} reviewer", "signed", f"{piece_id} version {version}")
        if all(r in piece["signoffs"] for r in ROLES):
            piece["status"] = "approved"
            self.record("pipeline", "approved", f"{piece_id} has all three sign-offs")
        return piece

    def reject(self, piece_id: str, role: str, reason: str) -> dict:
        piece = self._open(piece_id)
        if role not in ROLES:
            raise Refused("Unknown reviewer role.", 422)
        piece["status"] = "rejected"
        self.record(f"{role} reviewer", "rejected", f"{piece_id}: {reason or 'no reason given'}")
        return piece

    def release(self, piece_id: str, lose_reply: bool) -> dict:
        piece = self.get(piece_id)
        if piece["status"] not in ("approved", "partly released", "released"):
            raise Refused(f"{piece_id} is {piece['status']}. Only an approved piece can be released.")
        audience = CHANNELS[piece["channel"]]["audience"]
        for target in connectors.TARGETS:
            result = connectors.deliver(self.records, piece, audience, target, lose_reply and target == "email")
            piece["deliveries"] = (piece["deliveries"] + [result])[-12:]
            self.record("pipeline", f"delivery {result['result']}", f"{piece_id} to {target}, key {result['key']}")
        piece["status"] = "partly released" if lose_reply else "released"
        return piece

    def withdraw(self, event: dict) -> dict:
        if event["event_id"] in self.seen_events:
            self.record("content vault", "repeat event ignored", event["event_id"])
            return {"duplicate": True, "recalled": [], "reopened": []}
        claim = self.claims.get(event["claim_id"])
        if not claim:
            raise Refused("Unknown claim.", 422)
        self.seen_events.add(event["event_id"])
        claim["status"] = "withdrawn"
        self.record("content vault", "claim withdrawn", f"{claim['id']}: {claim['topic']}")
        recalled, reopened = [], []
        for piece in self.pieces.values():
            if not any(x.get("claim_id") == claim["id"] for x in piece["lines"]):
                continue
            if piece["status"] in ("released", "partly released"):
                for target in connectors.TARGETS:
                    rec = self.records[target].get(connectors.key(piece, target))
                    if rec:
                        rec["state"] = "recalled"
                piece["status"] = "recalled"
                recalled.append(piece["id"])
                self.record("pipeline", "recalled", f"{piece['id']} pulled from every system that holds it")
            elif piece["status"] in ("approved", "in review"):
                piece["status"], piece["signoffs"] = "in review", {}
                reopened.append(piece["id"])
                self.record("pipeline", "sign-offs cleared", f"{piece['id']} uses the withdrawn claim")
        return {"duplicate": False, "recalled": recalled, "reopened": reopened}
