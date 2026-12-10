"""One identity per agent task: a signed, short-lived token that names exactly what it may read and write."""

import hashlib
import hmac
import secrets
import threading
import time
import uuid
from dataclasses import dataclass

from task_sandbox import world

TTL_S = 300


@dataclass
class Identity:
    id: str
    owner: str
    run_id: str
    read: tuple[str, ...]
    write: tuple[str, ...]
    expires: float
    token: str
    revoked: str | None = None

    def public(self) -> dict:
        return {"id": self.id, "owner": self.owner, "read": list(self.read), "write": list(self.write), "network": "none",
                "expires_in": 0 if self.revoked else max(0, int(self.expires - time.time())), "revoked": self.revoked,
                "token_prefix": self.token[:16]}


class Broker:
    def __init__(self, audit, clock=time.time) -> None:
        self.audit = audit
        self.clock = clock
        self._key = secrets.token_bytes(32)
        self._by_token: dict[str, Identity] = {}
        self._lock = threading.Lock()

    def mint(self, run_id: str, agent: str, owner: str) -> Identity:
        ident = f"agent://sim-fix/{agent}/{uuid.uuid4().hex[:6]}"
        expires = self.clock() + TTL_S
        sig = hmac.new(self._key, f"{ident}|{run_id}|{expires}".encode(), hashlib.sha256).hexdigest()
        i = Identity(ident, owner, run_id, world.GRANT_READ, world.GRANT_WRITE, expires, sig)
        with self._lock:
            self._by_token[sig] = i
            while len(self._by_token) > 200:
                self._by_token.pop(next(iter(self._by_token)))
        self.audit.append(run_id, "identity.issued", {"identity": ident, "owner": owner, "read": list(i.read),
                                                      "write": list(i.write), "network": "none", "ttl_s": TTL_S})
        return i

    def check(self, token: str, resource: str, action: str = "read") -> tuple[bool, str]:
        i = self._by_token.get(token)
        if not i:
            return False, "unknown token"
        if i.revoked:
            ok, why = False, f"identity revoked ({i.revoked})"
        elif self.clock() > i.expires:
            ok, why = False, "identity expired"
        elif resource not in (i.write if action == "write" else i.read):
            ok, why = False, f"outside this task's {action} grant"
        else:
            ok, why = True, "in grant"
        self.audit.append(i.run_id, f"access.{'allowed' if ok else 'refused'}",
                          {"identity": i.id, "resource": resource, "action": action, "reason": why})
        return ok, why

    def revoke(self, i: Identity, reason: str) -> None:
        if not i.revoked:
            i.revoked = reason
            self.audit.append(i.run_id, "identity.revoked", {"identity": i.id, "reason": reason})
