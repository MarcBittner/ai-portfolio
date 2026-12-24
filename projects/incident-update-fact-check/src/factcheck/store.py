"""Shared in-memory state and a stand-in status page that can lose a reply."""
import copy
import hashlib
import threading

from .rules import AUDIENCES, EXTERNAL, check, hhmm, template
from .seed import CADENCE, fresh_state


class Refused(Exception):
    def __init__(self, status: int, detail: str, findings: list | None = None):
        super().__init__(detail)
        self.status, self.detail, self.findings = status, detail, findings or []


class StatusPage:
    """Keeps one post per key, so asking again can never post twice."""

    def __init__(self):
        self.posts: dict[str, dict] = {}
        self.failure = "lost_reply"

    def send(self, key: str, text: str) -> None:
        failure, self.failure = self.failure, None
        if failure != "lost_request":
            self.posts.setdefault(key, {"text": text})
        if failure:
            raise TimeoutError


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.state = fresh_state()
            self.status_page = StatusPage()

    def snapshot(self) -> dict:
        with self.lock:
            return copy.deepcopy(self.state)

    def incident(self, incident_id: str) -> dict:
        inc = self.state["incidents"].get(incident_id)
        if not inc:
            raise Refused(404, "No such incident.")
        return inc

    def check(self, incident_id: str, audience: str, text: str) -> list[dict]:
        with self.lock:
            self.incident(incident_id)
            return check(text, self.state, incident_id, audience)

    def publish(self, incident_id: str, audience: str, text: str) -> None:
        with self.lock:
            inc = self.incident(incident_id)
            if inc["pending"]:
                raise Refused(409, "An update is still unconfirmed. Press Retry publish first.")
            found = check(text, self.state, incident_id, audience)
            if found:
                raise Refused(422, "Not sent. The update does not match the incident record.", found)
            seed = f"{incident_id}|{audience}|{len(inc['published'])}|{text}"
            post = {"key": hashlib.sha256(seed.encode()).hexdigest()[:16], "audience": audience, "text": text,
                    "at": self.state["now"]}
            self._send(inc, post)

    def _send(self, inc: dict, post: dict) -> None:
        if post["audience"] == "status_page":
            try:
                self.status_page.send(post["key"], post["text"])
            except TimeoutError:
                inc["pending"] = post
                self.state["now"] += 2
                raise Refused(424, "The status page did not answer in time. We do not know whether it posted.") from None
        self._record(inc, post)

    def _record(self, inc: dict, post: dict) -> None:
        inc["pending"] = None
        inc["published"].append({k: post[k] for k in ("audience", "text", "at")})
        if post["audience"] in EXTERNAL:
            inc["last_update"] = post["at"]

    def retry(self, incident_id: str) -> str:
        with self.lock:
            inc = self.incident(incident_id)
            post = inc["pending"]
            if not post:
                raise Refused(409, "Nothing is waiting for a retry.")
            if post["key"] in self.status_page.posts:
                self._record(inc, post)
                return "already_posted"
            # It never arrived, and the facts may have moved since it was written.
            found = check(post["text"], self.state, incident_id, post["audience"])
            if found:
                inc["pending"] = None
                raise Refused(422, "It never arrived, and it is no longer true, so it was not resent.", found)
            self._send(inc, post)
            return "sent"

    def reading(self, incident_id: str) -> str:
        with self.lock:
            inc = self.incident(incident_id)
            if not inc["readings"]:
                raise Refused(409, "No further reading for this incident. Reset sample data to replay.")
            r = inc["readings"].pop(0)
            inc["error_now"] = r["error_now"]
            self.state["now"] += 4
            return r["note"]

    def signoff(self, incident_id: str) -> None:
        with self.lock:
            inc = self.incident(incident_id)
            if inc["data"] == "ruled_out" or inc["legal_signoff"]:
                raise Refused(409, "No Legal sign-off is waiting on this incident.")
            inc["legal_signoff"] = True


def stale(state: dict, incident_id: str) -> dict | None:
    """The newest update per audience is what people still believe. Is any of it now false?"""
    published = state["incidents"][incident_id]["published"]
    for audience in AUDIENCES:
        latest = next((p for p in reversed(published) if p["audience"] == audience), None)
        if latest:
            found = check(latest["text"], state, incident_id, audience, published=True)
            if found:
                return {"audience": audience, "reasons": found, "sent_at": hhmm(latest["at"]),
                        "text": template(state, incident_id, audience, correction=True)}
    return None


def view(state: dict) -> dict:
    now, out = state["now"], []
    for inc in state["incidents"].values():
        due = inc["last_update"] + CADENCE[inc["sev"]]
        cause = inc["cause"]
        out.append({
            **{k: inc[k] for k in ("id", "sev", "title", "phase", "room", "draft", "legal_signoff")},
            "last_update": hhmm(inc["last_update"]), "due": hhmm(due), "due_min": due, "overdue_minutes": max(0, now - due),
            "facts": [
                ["Phase", inc["phase"], "confirmed"],
                ["Started", f"{hhmm(inc['started'])} UTC", "confirmed"],
                ["Region", inc["region"], "confirmed"],
                ["Failing at peak", f"{inc['peak']:g}%", "confirmed"],
                ["Failing now", f"{inc['error_now']:g}% (normal {inc['baseline']:g}%)", "confirmed"],
                ["Cause", cause["text"], cause["status"]],
                ["Data exposure", "ruled out" if inc["data"] == "ruled_out" else "not ruled out",
                 "confirmed" if inc["data"] == "ruled_out" else "open"],
            ],
            "needs_signoff": inc["data"] != "ruled_out" and not inc["legal_signoff"],
            "has_reading": bool(inc["readings"]),
            "pending": inc["pending"] and {"text": inc["pending"]["text"]},
            "published": [{**p, "at": hhmm(p["at"])} for p in reversed(inc["published"])],
            "correction": stale(state, inc["id"]),
        })
    out.sort(key=lambda i: (not i["correction"], not i["pending"], i["due_min"]))
    return {"now": hhmm(now), "headline": headline(out), "incidents": out}


def headline(incidents: list[dict]) -> str:
    top = incidents[0]
    name = f"SEV{top['sev']}"
    if top["correction"]:
        return f"What we last said about the {name} is no longer true. A correction is due."
    if top["pending"]:
        return f"We do not know whether the {name} status page update went out."
    if top["overdue_minutes"]:
        return (f"The {name} customer update is {top['overdue_minutes']} minutes overdue. "
                f"Customers have heard nothing since {top['last_update']} UTC.")
    return f"No update is late. Next one due at {top['due']} UTC ({name})."
