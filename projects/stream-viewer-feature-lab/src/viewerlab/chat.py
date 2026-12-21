from __future__ import annotations

import math
import re
from collections.abc import Callable

MAX_LEN = 200
MIN_GAP = 1.5
DUP_WINDOW = 10.0
BLOCKED = ("buy followers", "free coins", "spamlink")
LINK = re.compile(r"https?://|www\.", re.I)

USERS = ["maya_k", "dj_orbit", "pixelpilot", "nightowl88", "tessa.v", "bigwave", "quietstorm", "r0bin", "lumen", "kodiak"]
LINES = [
    "this transition is so smooth",
    "who else is here from the last stream?",
    "the bass drop at the start was huge",
    "can you play the second set again later?",
    "chat is moving fast tonight",
    "audio is perfect on my end",
    "first time watching live, loving it",
    "quality just jumped up, nice",
    "hello from the back row",
    "that encore though",
    "anyone else seeing a tiny delay?",
    "clip that part please",
]


class Rejected(Exception):
    def __init__(self, code: str, message: str, status: int = 422, retry_after: int | None = None):
        super().__init__(message)
        self.code, self.message, self.status, self.retry_after = code, message, status, retry_after

    def body(self) -> dict:
        return {"code": self.code, "message": self.message, "retry_after": self.retry_after}


def normalize(text: str) -> str:
    return " ".join(text.split())


def check_text(text: str) -> str:
    clean = normalize(text)
    if not clean:
        raise Rejected("empty", "Type a message first.")
    if len(clean) > MAX_LEN:
        raise Rejected("too_long", f"Messages can be at most {MAX_LEN} characters; this one is {len(clean)}.")
    if LINK.search(clean):
        raise Rejected("link", "Links are not allowed in chat.")
    low = clean.lower()
    if any(b in low for b in BLOCKED):
        raise Rejected("blocked", "That message matches a blocked phrase.")
    return clean


class ChatRoom:
    def __init__(self, clock: Callable[[], float], interval: float = 2.0, backfill: int = 15):
        self.clock = clock
        self.interval = interval
        self.t0 = clock() - backfill * interval
        self.messages: list[dict] = []
        self._next_id = 1
        self._synth = 0
        self._last: dict[str, tuple[float, str]] = {}
        self.advance()

    def advance(self) -> None:
        due = int((self.clock() - self.t0) / self.interval) + 1
        while self._synth < due:
            k = self._synth
            self._add(USERS[(k * 7) % len(USERS)], LINES[(k * 5) % len(LINES)], "viewer", self.t0 + k * self.interval)
            self._synth += 1

    def _add(self, user: str, text: str, kind: str, t: float) -> dict:
        msg = {"id": self._next_id, "user": user, "text": text, "kind": kind, "t": round(t - self.t0, 1)}
        self._next_id += 1
        self.messages.append(msg)
        del self.messages[:-500]
        return msg

    def since(self, after: int, limit: int = 50) -> list[dict]:
        self.advance()
        limit = 30 if after <= 0 else limit
        return [m for m in self.messages if m["id"] > after][-limit:]

    def send(self, sid: str, text: str) -> dict:
        self.advance()
        clean = check_text(text)
        now = self.clock()
        prev = self._last.get(sid)
        if prev and now - prev[0] < MIN_GAP:
            raise Rejected("slow_down", f"Slow down: one message every {MIN_GAP:g} seconds.", 429, math.ceil(MIN_GAP - (now - prev[0])))
        if prev and prev[1] == clean.lower() and now - prev[0] < DUP_WINDOW:
            raise Rejected("duplicate", "You just sent that message.")
        self._last[sid] = (now, clean.lower())
        return self._add(f"viewer-{sid[:4]}", clean, "you", now)

    def viewers(self) -> int:
        return 12400 + int(1800 * math.sin((self.clock() - self.t0) / 20))
