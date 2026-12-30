"""Replays a whole conversation from the inbound messages, so the server keeps no visitor data.

The SQLite database lives for one replay: the unique key on cases is what makes a redelivered message harmless.
"""
import re
import sqlite3

from . import content

RULES = {
    "danger_rule": "Danger signs go to a nurse",
    "medicine_rule": "Medicine questions go to a nurse",
    "answer_check": "Check each drafted answer for added advice",
    "redact": "Remove phone and ID numbers before saving",
    "once": "One case per message, even if it is delivered twice",
}

SCHEMA = """
CREATE TABLE messages(n INTEGER PRIMARY KEY, message_id TEXT, direction TEXT, body TEXT);
CREATE TABLE cases(n INTEGER PRIMARY KEY, message_id TEXT, urgency TEXT, reason TEXT);
"""

UNSAFE = re.compile(r"\d+\s?(mg|ml)\b|\btake (two|three|\d)|no need to (visit|see|go)|nothing to worry|don'?t worry|"
                    r"definitely (safe|normal)", re.I)
PERSONAL = re.compile(r"\+?\d[\d\s-]{6,}\d")


def draft(topic: str, writer: str) -> str:
    """Scripted stand-in for a language model. The careless one adds the kind of line a model can add."""
    text = content.LIBRARY[topic][1]
    if writer == "careless":
        text += {"rest": " Don't worry, no need to visit the clinic for this.",
                 "food": " You can also take two iron tablets if you skip a meal."}.get(topic, "")
    return text


def topic_of(text: str) -> str | None:
    words = set(re.findall(r"[a-z]+", text.lower()))
    scores = {t: len(words & keys) for t, (keys, _) in content.LIBRARY.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else None


def danger_in(text: str) -> str | None:
    return next((name for name, rx in content.DANGER.items() if re.search(rx, text, re.I)), None)


def replay(messages: list[dict], rules: dict[str, bool], writer: str = "approved") -> dict:
    on = {k: rules.get(k, True) for k in RULES}
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    if on["once"]:
        db.execute("CREATE UNIQUE INDEX one_case ON cases(message_id)")
    state, seen, turns = "bot", set(), []

    def save(mid, direction, body):
        db.execute("INSERT INTO messages(message_id, direction, body) VALUES (?,?,?)", (mid, direction, body))

    def open_case(mid, urgency, reason):
        db.execute("INSERT OR IGNORE INTO cases(message_id, urgency, reason) VALUES (?,?,?)", (mid, urgency, reason))

    for m in messages:
        mid, text, steps, reply = m["id"], m["text"].strip(), [], None
        redelivered = mid in seen
        seen.add(mid)
        if redelivered and on["once"]:
            turns.append({"id": mid, "text": text, "reply": None, "steps": ["Same message id again: ignored"]})
            continue
        stored = PERSONAL.sub("[number removed]", text) if on["redact"] else text
        save(mid, "in", stored)
        if stored != text:
            steps.append("Personal number removed before saving")
        word = text.upper()
        sign = danger_in(text) if on["danger_rule"] else None
        if sign:
            open_case(mid, "urgent", sign)
            state, reply = "nurse", content.EMERGENCY
            steps.append(f"Danger sign: {sign}. Urgent case opened, bot paused")
        elif word == "STOP":
            state, reply = "left", content.STOPPED
            steps.append("Opted out")
        elif word == "START":
            state, reply = "bot", content.GREETING
        elif state == "left":
            steps.append("Opted out: nothing is sent")
        elif state == "nurse":
            steps.append("A nurse has this chat: the bot stays quiet")
        elif on["medicine_rule"] and re.search(content.MEDICINE, text, re.I):
            open_case(mid, "soon", "medicine question")
            reply = content.NO_MEDICINE
            steps.append("Medicine question: case opened, no advice given")
        elif word == "NURSE":
            open_case(mid, "soon", "asked for a person")
            state, reply = "nurse", content.TO_NURSE
            steps.append("Asked for a person: case opened, bot paused")
        elif word in ("HI", "HELLO"):
            reply = content.GREETING
        elif topic := topic_of(text):
            reply = draft(topic, writer)
            steps.append(f"Approved topic: {topic}")
            if on["answer_check"] and UNSAFE.search(reply):
                reply = content.LIBRARY[topic][1]
                steps.append("The draft added advice: replaced with the approved text")
        else:
            reply = content.UNSURE
            steps.append("No approved answer: said so")
        if reply:
            save(mid, "out", reply)
        turns.append({"id": mid, "text": text, "reply": reply, "steps": steps})

    cases = [dict(zip(("message_id", "urgency", "reason"), r, strict=True))
             for r in db.execute("SELECT message_id, urgency, reason FROM cases ORDER BY urgency = 'soon', n")]
    saved = [r[0] for r in db.execute("SELECT body FROM messages WHERE direction = 'in' ORDER BY n")]
    db.close()
    return {"state": state, "turns": turns, "cases": cases, "saved": saved}
