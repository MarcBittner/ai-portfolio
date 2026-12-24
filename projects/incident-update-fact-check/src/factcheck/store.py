"""One visitor's copy of the incidents, held in memory, and a stand-in status page that can lose a reply."""
import copy
import hashlib
import secrets
import threading

from .rules import AUDIENCES, EXTERNAL, check, hhmm, latest, promises, template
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
            self.state = {"run": secrets.token_hex(4), **fresh_state()}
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
            before = latest(inc, audience)
            if before and before["text"] == text:
                raise Refused(409, f"Not sent. This exact update was already sent at {hhmm(before['at'])} UTC.")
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
            time = hhmm(self.state["now"])
            inc["sources"]["error_now"] = f"Error monitor, {time}"
            return f"New reading at {time} UTC: {r['error_now']:g}% failing. {r['note']}."

    def signoff(self, incident_id: str, audience: str, text: str) -> None:
        """Legal signs the words, not the incident, so a later edit needs a new sign-off."""
        with self.lock:
            inc = self.incident(incident_id)
            if inc["data"] == "ruled_out":
                raise Refused(409, "Data exposure is ruled out for this incident. No Legal sign-off is needed.")
            found = [f for f in check(text, self.state, incident_id, audience) if f["rule"] != "legal"]
            if found:
                raise Refused(422, "Fix this before Legal is asked to sign:", found)
            inc["legal_signoff"] = text


def stale(state: dict, incident_id: str, only: str | None = None) -> dict | None:
    """The newest update per audience is what people still believe. Is any of it now false?"""
    for audience in [only] if only else AUDIENCES:
        last = latest(state["incidents"][incident_id], audience)
        if last:
            found = check(last["text"], state, incident_id, audience, published=True)
            if found:
                return {"audience": audience, "reasons": found, "sent_at": hhmm(last["at"]),
                        "text": template(state, incident_id, audience, correction=True)}
    return None


def view(state: dict) -> dict:
    now, out = state["now"], []
    for inc in state["incidents"].values():
        heard = max((p for p in inc["published"] if p["audience"] in EXTERNAL), key=lambda p: p["at"])
        due = max(promises(heard["text"]), default=heard["at"] + CADENCE[inc["sev"]])
        cause = inc["cause"]
        facts = [
            ("phase", "Phase", inc["phase"], "confirmed"),
            ("started", "Started", f"{hhmm(inc['started'])} UTC", "confirmed"),
            ("region", "Region", inc["region"], "confirmed"),
            ("peak", "Failing at peak", f"{inc['peak']:g}%", "confirmed"),
            ("error_now", "Failing now", f"{inc['error_now']:g}% (normal {inc['baseline']:g}%)", "confirmed"),
            ("cause", "Cause", cause["text"], cause["status"]),
            ("data", "Data exposure", "ruled out" if inc["data"] == "ruled_out" else "not ruled out",
             "confirmed" if inc["data"] == "ruled_out" else "open"),
        ]
        if inc["in_place"]:
            facts.append(("in_place", "In place", inc["in_place"], "confirmed"))
        out.append({
            **{k: inc[k] for k in ("id", "sev", "title", "phase", "room", "draft", "legal_signoff")},
            "last_update": hhmm(heard["at"]), "due": hhmm(due), "due_min": due, "overdue_minutes": max(0, now - due),
            "facts": [{"name": name, "value": value, "status": status, "source": inc["sources"][key]}
                      for key, name, value, status in facts],
            "needs_legal": inc["data"] != "ruled_out",
            "has_reading": bool(inc["readings"]),
            "pending": inc["pending"] and {"text": inc["pending"]["text"]},
            "published": [{**p, "at": hhmm(p["at"])} for p in reversed(inc["published"])],
            "correction": stale(state, inc["id"]),
        })
    out.sort(key=lambda i: (not i["correction"], not i["pending"], i["due_min"]))
    return {"run": state["run"], "now": hhmm(now), "headline": headline(out), "incidents": out}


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
