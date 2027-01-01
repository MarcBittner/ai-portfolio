"""Runs one call: the clinic makes sound, the agent names it and acts as the chart allows."""

import re
from functools import lru_cache

from . import guard
from .chart import CHART, Machine
from .clinic import TICK, Clinic, ticks
from .ears import classify, unmistakable

LISTEN_CHOICES = tuple(x / 4 for x in range(2, 17))  # 0.5 to 4 seconds
START_LISTEN = 1.5
NEW_SOUND = 1.2  # this much quiet, then sound: something new to name
SPEAK_AFTER = 0.4  # the agent waits for this much quiet before it talks
GREETING_END = 3.0
REPLY_END = 0.6  # quiet that ends an answer or a menu clause
LIMIT = 150.0

KIND_OF_STATE = {"menu": "menu", "press_key": "menu", "screener": "menu", "on_hold": "hold",
                 "voicemail": "voicemail", "leave_message": "voicemail",
                 "confirm_clinic": "person", "request_records": "person"}
NUMBERS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
           "eight": "8", "nine": "9"}


def records_key(text):
    """The key a menu offers for records, from its own words."""
    for clause in re.split(r"[.?!]", text.lower().replace(",", "")):
        if "record" not in clause:
            continue
        found = re.findall(r"(?:press|option) (\d|" + "|".join(NUMBERS) + r")\b", clause)
        if found:
            return NUMBERS.get(found[-1], found[-1])
    return ""


class Window:
    """What has been heard since a new sound began."""

    def __init__(self, now):
        self.start = now
        self.words, self.run, self.longest, self.speech = [], 0, 0, 0
        self.open = True  # not yet named


class Agent:
    def __init__(self, clinic, listen, wording, source):
        self.clinic, self.listen = clinic, listen
        self.wording, self.source = wording, source
        self.machine = Machine()
        self.window = None
        self.quiet = 10_000
        self.music = False
        self.beeping = False
        self.busy_until = 0
        self.saying = None
        self.confirmed = False
        self.reply = None  # words heard since the agent last spoke
        self.menu_words = []
        self.key = ""
        self.todo = []
        self.now = 0
        self.decisions, self.actions, self.states = [], [], []
        self.heard, self.gap = {}, 0
        self.states.append((0.0, self.machine.state))

    def fire(self, event):
        before = self.machine.state
        if not self.machine.fire(event):
            return False
        state = self.machine.state
        self.states.append((self.now * TICK, state))
        if KIND_OF_STATE.get(state) != "person" and KIND_OF_STATE.get(state):
            self.confirmed = False
        if state == "menu" and before != "press_key":
            self.menu_words = list(self.window.words) if self.window else []
        self.todo = [s for s in self.machine.sends if s in
                     ("do.press_key", "do.say_who", "do.leave_message", "do.ask_if_clinic", "do.ask_for_records")]
        return True

    def hear(self, sound, now):
        self.now, self.sound = now, sound
        heard = sound.speaking or sound.music
        fresh = heard and self.quiet >= ticks(NEW_SOUND)
        if sound.music != self.music or (fresh and (self.window is None or not self.window.open)):
            self.window = Window(now) if heard else None
        self.music = sound.music
        self.quiet = 0 if sound.speaking or sound.beep else self.quiet + 1
        self.gap = 0 if sound.speaking else self.gap + 1
        window = self.window
        if window:
            if sound.speaking:
                window.run = window.run + 1 if self.quiet == 0 else 1
                window.speech += 1
                window.longest = max(window.longest, window.run)
            elif self.quiet >= ticks(0.5):
                window.run = 0
        if sound.word:
            said = self.heard.setdefault(sound.part, [])
            if said and self.gap >= ticks(1.0):
                said.append("…")
            said.append(sound.word)
            self.gap = 0
            if window:
                window.words.append(sound.word)
            self.menu_words.append(sound.word)
            if self.reply is not None:
                self.reply.append(sound.word)
        beep_over = self.beeping and not sound.beep
        self.beeping = sound.beep
        if sound.beep and self.machine.state not in ("voicemail", "leave_message"):
            self.decide("voicemail", [{"kind": "voicemail", "by": "timing", "what": "a beep"}])
        if beep_over:
            self.fire("heard.beep")
        if window and window.open and not sound.ringing and now - window.start >= ticks(self.listen):
            kind, cues = classify(window.words, window.longest * TICK, window.speech * TICK,
                                  self.quiet * TICK, sound.music, False)
            if kind:
                window.open = False
                self.decide(kind, cues, window.words)
        elif window and sound.word:
            kind, cues = unmistakable(window.words)
            if kind and kind != KIND_OF_STATE.get(self.machine.state):
                self.decide(kind, cues, window.words)
        self.conversation()

    def decide(self, kind, cues, words=()):
        true_now = self.sound.truth
        named = "menu" if kind == "screener" else kind
        if true_now:
            self.decisions.append({"at": round(self.now * TICK, 1), "kind": named, "said": kind, "cues": cues,
                                   "words": " ".join(words), "truth": true_now, "part": self.sound.part})
        self.fire(f"heard.{kind}")

    def conversation(self):
        state = self.machine.state
        paused = self.quiet >= ticks(REPLY_END)
        if state in ("confirm_clinic", "request_records") and self.reply and paused:
            text = " ".join(self.reply).lower()
            if state == "confirm_clinic" and re.match(r"(yes|yeah|speaking|correct)\b", text) and "hold" not in text:
                self.confirmed = True
                self.reply = None
                self.fire("heard.yes")
            elif state == "request_records" and "we will send" in text:
                self.fire("heard.accepted")
        elif state == "menu":
            key = records_key(" ".join(self.menu_words))
            if key and paused:
                self.key = key
                self.fire("heard.option")
            elif self.menu_words and self.quiet >= ticks(2.5):
                self.key = "0"
                self.fire("heard.option")
        elif state == "voicemail" and self.quiet >= ticks(GREETING_END):
            self.fire("heard.greeting_end")

    def act(self):
        now = self.now
        if self.saying and now >= self.busy_until:
            intent, started = self.saying
            self.saying = None
            self.clinic.speech(intent, started, now)
            if (self.machine.state, intent) in (("screener", "say_who"), ("leave_message", "leave_message")):
                self.window = None
                self.fire("sent.words")
            else:
                self.window, self.reply = None, []
        if self.saying or not self.todo:
            return
        step = self.todo[0]
        if step == "do.press_key":
            self.todo = []
            self.log(f"pressed {self.key}", "")
            self.clinic.press(self.key)
            self.window, self.menu_words = None, []
            self.fire("sent.key")
        elif self.quiet >= ticks(SPEAK_AFTER) or step in ("do.leave_message", "do.ask_for_records"):
            self.todo = []
            intent = step.removeprefix("do.")
            text, source = guard.sentence(intent, self.clinic.call.clinic, self.confirmed,
                                          recorded=self.wording, source=self.source)
            self.log(intent, text, source)
            if intent == "ask_if_clinic" and self.clinic.part.type == "person":
                self.clinic.waits.append(max(0, now - self.clinic.spoken_until) * TICK)
            length = ticks(0.25 * len(text.split()))
            self.saying, self.busy_until = (intent, now), now + length
            self.clinic.quiet_since = now + length
            if self.clinic.part.type == "person":
                self.clinic.spoken_until = max(self.clinic.spoken_until, now + length)

    def log(self, did, sentence, source=""):
        self.actions.append({"at": round(self.now * TICK, 1), "did": did, "sentence": sentence, "source": source,
                             "state": self.machine.state, "truth": self.clinic.truth,
                             "part": self.clinic.index})


def run(call, listen, wording, source):
    clinic = Clinic(call)
    agent = Agent(clinic, listen, wording, source)
    parts = [{"part": 0, "from": 0.0, "belief": None}]
    while not (clinic.over or agent.machine.done) and clinic.now < ticks(LIMIT):
        sound = clinic.step()
        if clinic.over:
            break
        agent.hear(sound, clinic.now)
        clinic.transferring()
        if not (clinic.over or agent.machine.done):
            agent.act()
        if not clinic.over and clinic.index != parts[-1]["part"]:
            parts[-1]["belief"] = KIND_OF_STATE.get(agent.machine.state)
            parts.append({"part": clinic.index, "from": round(clinic.now * TICK, 1), "belief": None})
    end = round(clinic.now * TICK, 1)
    parts[-1]["belief"] = KIND_OF_STATE.get(agent.machine.state)
    if agent.machine.state == "message_left" or clinic.result == "message_left":
        outcome = "message_left" if clinic.result == "message_left" else "failed"
    else:
        outcome = "reached" if clinic.result == "reached" else "failed"
    if not clinic.result:
        agent.now = clinic.now
        agent.fire("line.hangup")
    return clinic, agent, parts, end, outcome


def _stretches(call, agent, parts, end):
    out = []
    for i, seen in enumerate(parts):
        part = call.parts[seen["part"]]
        if part.kind is None:
            continue
        stop = parts[i + 1]["from"] if i + 1 < len(parts) else end
        decided = [d for d in agent.decisions if d["part"] == seen["part"] and d["truth"] == part.kind]
        out.append({
            "from": seen["from"], "to": stop, "truth": part.kind, "type": part.type,
            "taken": decided[0]["kind"] if decided else seen["belief"],
            "decided": decided[0] if decided else None,
            "later": [d for d in decided[1:] if d["kind"] != decided[0]["kind"]][:1],
            "heard": " ".join(agent.heard.get(seen["part"], [])).replace(" |", ""),
            "part": seen["part"], "music": part.type == "hold",
        })
    return out


def _wrong_turn(clinic, agent, outcome, end):
    """The first thing that went wrong, whether or not the call was saved later."""
    wrong = next((d for d in agent.decisions if d["kind"] != d["truth"]), None)
    if wrong:
        return {"at": wrong["at"], "kind": "name", "took": wrong["kind"], "was": wrong["truth"],
                "cues": wrong["cues"], "text": ""}
    if outcome != "failed":
        return None
    why = _how_it_ended(clinic, agent) or ("the agent never got to ask for the records" if not agent.machine.done
                                           else "the call ended without the records request")
    return {"at": end, "kind": "act", "took": None, "was": clinic.truth, "cues": [], "text": why}


def _how_it_ended(clinic, agent):
    asked = [a for a in agent.actions if a["did"] == "ask_if_clinic"]
    if asked and not agent.confirmed and clinic.why.startswith("the person hung up: the line stayed silent"):
        last = asked[-1]
        then = ("got no yes, and only waited" if last["part"] == clinic.index
                else "before this person was on the line, and never asked them")
        return f"the person hung up. The agent had asked its question at {last['at']} s, {then}"
    return clinic.why


def _replay(call, listen, wording=None, source="recorded"):
    clinic, agent, parts, end, outcome = run(call, listen, wording or guard.RECORDED, source)
    return {
        "number": call.number, "clinic": call.clinic, "title": call.title, "split": call.split,
        "listen": listen, "outcome": outcome, "reached": outcome != "failed", "seconds": end,
        "why": _how_it_ended(clinic, agent), "hellos": clinic.hellos, "waits": clinic.waits,
        "stretches": _stretches(call, agent, parts, end),
        "decisions": agent.decisions, "actions": agent.actions,
        "states": [{"at": round(at, 1), "state": state} for at, state in agent.states],
        "wrong_turn": _wrong_turn(clinic, agent, outcome, end),
    }


@lru_cache(maxsize=2000)
def _recorded(call, listen):
    return _replay(call, listen)


def replay(call, listen, wording=None, source="recorded"):
    return _replay(call, listen, wording, source) if wording else _recorded(call, listen)


__all__ = ["CHART", "LISTEN_CHOICES", "START_LISTEN", "replay"]
