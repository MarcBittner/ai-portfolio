"""One visitor's copy of the community: Slack events in, approved posts out, all audited."""

import threading
from collections import OrderedDict

from .forum import PUBLIC, TODAY, Message, seed, titles
from .search import Index


class Workspace:
    def __init__(self):
        self.index = Index(seed(), titles())
        self.seen: set[str] = set()
        self.posted: dict[str, str] = {}
        self.audit: list[dict] = []
        self.lock = threading.Lock()

    def log(self, action: str, detail: str) -> None:
        self.audit.append({"n": len(self.audit) + 1, "action": action, "detail": detail})
        del self.audit[:-100]

    def slack_event(self, event_id: str, channel: str, text: str) -> dict:
        """Slack redelivers events it thinks failed, so ingest is idempotent on event_id."""
        with self.lock:
            if event_id in self.seen:
                self.log("event_ignored", f"{event_id} already processed")
                return {"status": "duplicate", "indexed": False}
            if channel not in PUBLIC:
                self.log("event_rejected", f"{event_id}: channel #{channel} is not indexed")
                return {"status": "rejected", "indexed": False}
            if len(self.seen) >= 25:
                return {"status": "limit", "indexed": False}
            self.seen.add(event_id)
            tid = f"t9{len(self.seen):02d}"
            self.index.add(Message(f"{tid}.1", tid, channel, "you", TODAY.isoformat(), text),
                           text[:60])
            self.log("event_indexed", f"{event_id} -> #{channel} {tid}.1")
            return {"status": "indexed", "indexed": True, "thread": tid}

    def approve(self, item_id: str, text: str) -> dict:
        with self.lock:
            if item_id in self.posted:
                self.log("post_blocked", f"{item_id} was already posted")
                return {"status": "already_posted"}
            if "http" in text.lower():
                self.log("post_blocked", f"{item_id}: links need a second reviewer")
                return {"status": "blocked", "reason": "Links need a second reviewer."}
            self.posted[item_id] = text
            self.log("posted", f"{item_id} to #events (simulated): {text[:80]}")
            return {"status": "posted_simulated"}


_spaces: "OrderedDict[str, Workspace]" = OrderedDict()
_spaces_lock = threading.Lock()


def workspace(visitor: str) -> Workspace:
    with _spaces_lock:
        ws = _spaces.pop(visitor, None) or Workspace()
        _spaces[visitor] = ws
        while len(_spaces) > 100:
            _spaces.popitem(last=False)
        return ws


def reset(visitor: str) -> None:
    with _spaces_lock:
        _spaces.pop(visitor, None)
