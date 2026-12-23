"""Store and forward: every report is on disk before anything is sent."""

import json
import sqlite3
import threading

from .adapters import SOURCES, Rejected, normalise, to_cot
from .partner import PartnerLink
from .scenario import BATCHES

LINKS = {"down": 0, "thin": 1200, "up": None}
MAX_MESSAGES = 200
MAX_SESSIONS = 500


class Refused(ValueError):
    pass


class Store:
    def __init__(self, path: str, partner: PartnerLink) -> None:
        self.partner = partner
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS session (id TEXT PRIMARY KEY, data TEXT NOT NULL)")

    def load(self, session: str) -> dict:
        row = self.db.execute("SELECT data FROM session WHERE id = ?", (session,)).fetchone()
        if row:
            return json.loads(row[0])
        return {
            "minute": 0,
            "batch": 0,
            "link": "down",
            "mappings": {k: dict(v["mapping"]) for k, v in SOURCES.items()},
            "messages": [],
            "notes": [],
        }

    def _save(self, session: str, state: dict) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO session VALUES (?, ?)", (session, json.dumps(state)))
            self.db.execute(
                "DELETE FROM session WHERE rowid NOT IN (SELECT rowid FROM session ORDER BY rowid DESC LIMIT ?)",
                (MAX_SESSIONS,),
            )

    def reset(self, session: str) -> None:
        with self.lock, self.db:
            self.db.execute("DELETE FROM session WHERE id = ?", (session,))

    def _convert(self, state: dict, message: dict) -> None:
        source = message["source"]
        try:
            track = normalise(source, message["raw"], state["mappings"][source], message["received_minute"])
        except Rejected as error:
            message.update(status="rejected", reason=str(error))
            return
        cot = to_cot(track)
        message.update(status="queued", reason="", track=track, cot=cot,
                       priority=track["priority"], bytes=len(cot.encode()))

    def _accept(self, state: dict, source: str, raw: dict) -> dict | None:
        if source not in SOURCES:
            raise Refused(f"unknown source '{source}'")
        if any(m["source"] == source and m["raw"] == raw for m in state["messages"]):
            return None
        if len(state["messages"]) >= MAX_MESSAGES:
            raise Refused("the queue is full. Reset the exercise")
        message = {"seq": len(state["messages"]) + 1, "source": source, "raw": raw,
                   "received_minute": state["minute"], "priority": 3, "bytes": 0}
        self._convert(state, message)
        state["messages"].append(message)
        return message

    def ingest(self, session: str, source: str, raw: dict) -> dict:
        with self.lock:
            state = self.load(session)
            message = self._accept(state, source, raw)
            if message is None:
                return {"status": "duplicate"}
            self._save(session, state)
            return {"status": message["status"], "reason": message["reason"], "seq": message["seq"]}

    def receive_batch(self, session: str) -> str:
        with self.lock:
            state = self.load(session)
            if state["batch"] >= len(BATCHES):
                raise Refused("no more reports in this exercise. Reset to start again")
            state["minute"] += 2
            new = [self._accept(state, source, raw) for source, raw in BATCHES[state["batch"]]]
            state["batch"] += 1
            self._save(session, state)
            rejected = sum(1 for m in new if m and m["status"] == "rejected")
            return f"{len(new)} reports received, {rejected} rejected."

    def set_link(self, session: str, link: str) -> None:
        with self.lock:
            state = self.load(session)
            state["link"] = link
            self._save(session, state)

    def remap(self, session: str, source: str, mapping: dict) -> str:
        if source not in SOURCES:
            raise Refused(f"unknown source '{source}'")
        with self.lock:
            state = self.load(session)
            state["mappings"][source] = mapping
            held = [m for m in state["messages"] if m["source"] == source and m["status"] == "rejected"]
            for message in held:
                self._convert(state, message)
            self._save(session, state)
            fixed = sum(1 for m in held if m["status"] == "queued")
            return f"Mapping saved. {fixed} of {len(held)} rejected reports replayed into the queue."

    def send(self, session: str) -> str:
        with self.lock:
            state = self.load(session)
            state["minute"] += 1
            budget = LINKS[state["link"]]
            queued = sorted((m for m in state["messages"] if m["status"] == "queued"),
                            key=lambda m: (m["priority"], m["seq"]))
            if budget == 0:
                self._save(session, state)
                return f"Link is down. {len(queued)} reports stay queued on disk."
            sent = used = 0
            for message in queued:
                if budget is not None and used + message["bytes"] > budget:
                    break
                if not self.partner.publish(message["track"]):
                    break
                used += message["bytes"]
                sent += 1
                message.update(status="delivered", delivered_minute=state["minute"])
            self._save(session, state)
            return f"Sent {sent} reports ({used} bytes). {len(queued) - sent} still queued."

    def add_note(self, session: str, who: str, text: str) -> None:
        with self.lock:
            state = self.load(session)
            if len(state["notes"]) >= 20:
                raise Refused("20 notes is the limit for one exercise")
            state["notes"].append({"minute": state["minute"], "who": who, "text": text})
            self._save(session, state)
