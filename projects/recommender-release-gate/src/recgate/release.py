"""What one visitor has released. A canary step is simulated: nothing is deployed."""
from collections import OrderedDict

from .gate import LIMITS, judge
from .pipeline import FIELDS, fingerprint, run_cases

LIVE = {"model": "ranker-small", "prompt": "v3", "catalogue": "2026-11", "top_k": 3, "policy_filter": True}
STEPS = (5, 25, 100)
LABELS = {"model": "model", "prompt": "prompt", "catalogue": "game list", "top_k": "games shown", "policy_filter": "rules checked in code"}
SHOWN = {True: "on", False: "off"}
MAX_SESSIONS = 300


class ReleaseError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.message, self.status = message, status


def _word(field: str, value) -> str:
    return SHOWN[value] if field == "policy_filter" else str(value)


def evaluate(live: dict, new: dict, limits: dict) -> dict:
    a, b = run_cases(live), run_cases(new)
    result = judge(a, b, limits)
    changed = [{"case": y["case"], "slice": y["slice"], "region": y["region"], "self_excluded": y["self_excluded"],
                "before": x["shown"], "after": y["shown"], "refused": y["refused"]}
               for x, y in zip(a, b, strict=True) if x["shown"] != y["shown"] or y["refused"]]
    changed.sort(key=lambda c: not c["refused"])
    return {**result, "live": fingerprint(live), "new": fingerprint(new),
            "diff": [f"{LABELS[k]}: {_word(k, live[k])} → {_word(k, new[k])}" for k in FIELDS if live[k] != new[k]],
            "changed_total": len(changed), "changed": changed[:8]}


class Session:
    def __init__(self):
        self.live, self.previous, self.canary = dict(LIVE), None, None
        self.log: list[str] = []

    def start(self, new: dict, approver: str, reason: str, limits: dict | None = None) -> None:
        approver, reason = approver.strip(), reason.strip()
        if not approver:
            raise ReleaseError("approver: enter a name", 422)
        if self.canary:
            raise ReleaseError("a canary is already running: widen it or roll it back first")
        if new == self.live:
            raise ReleaseError("this bundle is already live")
        verdict = evaluate(self.live, new, limits or LIMITS)["verdict"]
        if verdict == "block":
            raise ReleaseError("blocked: a forbidden result cannot be approved by anyone", 403)
        if verdict == "review" and len(reason) < 15:
            raise ReleaseError("reason: a check failed, so write why you accept it (15 characters or more)", 422)
        self.canary = {"bundle": dict(new), "percent": STEPS[0]}
        self.log.append(f"{approver} started {fingerprint(new)} at {STEPS[0]} %" + (f", accepting: {reason}" if verdict == "review" else ""))

    def widen(self) -> None:
        if not self.canary:
            raise ReleaseError("no canary is running")
        percent = STEPS[STEPS.index(self.canary["percent"]) + 1]
        if percent == 100:
            self.previous, self.live, self.canary = self.live, self.canary["bundle"], None
            self.log.append(f"{fingerprint(self.live)} is live for everyone")
        else:
            self.canary["percent"] = percent
            self.log.append(f"{fingerprint(self.canary['bundle'])} widened to {percent} %")

    def rollback(self) -> None:
        if self.canary:
            self.log.append(f"canary {fingerprint(self.canary['bundle'])} stopped, {fingerprint(self.live)} serves everyone")
            self.canary = None
        elif self.previous:
            self.log.append(f"rolled back {fingerprint(self.live)} to {fingerprint(self.previous)}")
            self.live, self.previous = self.previous, None
        else:
            raise ReleaseError("nothing to roll back")

    def snapshot(self) -> dict:
        canary = self.canary and {**self.canary, "fingerprint": fingerprint(self.canary["bundle"])}
        return {"live": self.live, "live_fingerprint": fingerprint(self.live), "canary": canary,
                "can_rollback": bool(self.canary or self.previous), "log": self.log[-20:]}


class Store:
    def __init__(self):
        self._items: OrderedDict[str, Session] = OrderedDict()

    def get(self, sid: str) -> Session:
        s = self._items.setdefault(sid, Session())
        self._items.move_to_end(sid)
        while len(self._items) > MAX_SESSIONS:
            self._items.popitem(last=False)
        return s
