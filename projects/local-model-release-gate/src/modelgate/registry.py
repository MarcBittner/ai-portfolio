"""The gateway alias every application calls, and which release is behind it."""
import threading
import time
from collections import deque

from .gate import gate

ALIAS = "engineering-assistant"
QUOTA_PER_MINUTE = 20


class Registry:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.production, self.previous, self.canary = "r12", None, None
            self.requests, self.log, self.calls = 0, [], {}

    def _note(self, text: str):
        self.log.insert(0, {"at": time.strftime("%H:%M:%S", time.gmtime()), "event": text})
        del self.log[30:]

    def route(self, who: str) -> tuple[str, bool]:
        """Returns (release, is_canary); one request in ten goes to a canary. Raises when the caller is over quota."""
        with self.lock:
            now = time.monotonic()
            seen = self.calls.setdefault(who, deque())
            while seen and now - seen[0] > 60:
                seen.popleft()
            if len(seen) >= QUOTA_PER_MINUTE:
                raise PermissionError(f"quota: {QUOTA_PER_MINUTE} requests a minute per user")
            seen.append(now)
            self.requests += 1
            if self.canary and self.requests % 10 == 0:
                return self.canary, True
            return self.production, False

    def start_canary(self, candidate: str) -> dict:
        with self.lock:
            result = gate(candidate, self.production)
            if result["allowed"] and candidate != self.production:
                self.canary = candidate
                self._note(f"canary started: {candidate} takes 10% of requests")
            else:
                self._note(f"canary refused: {candidate}")
            return result

    def promote(self, candidate: str) -> dict:
        with self.lock:
            result = gate(candidate, self.production)
            if not result["allowed"]:
                self._note(f"promotion refused: {candidate} ({result['reasons'][0]})")
            elif candidate != self.production:
                self.previous, self.production, self.canary = self.production, candidate, None
                self._note(f"promoted: {candidate} now serves {ALIAS}")
            return result

    def rollback(self) -> bool:
        with self.lock:
            if self.canary:
                self._note(f"canary stopped: {self.canary}")
                self.canary = None
                return True
            if not self.previous:
                return False
            self._note(f"rolled back: {self.production} -> {self.previous}")
            self.production, self.previous = self.previous, None
            return True

    def snapshot(self) -> dict:
        with self.lock:
            return {"alias": ALIAS, "production": self.production, "previous": self.previous, "canary": self.canary, "log": list(self.log)}
