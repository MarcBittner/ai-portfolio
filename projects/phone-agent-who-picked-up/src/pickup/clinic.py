"""A scripted clinic that reacts to what the agent does. Time moves in ticks of 0.1 s.

It knows nothing about the agent's classifier: it hears only keys and spoken intents.
"""

from dataclasses import dataclass

TICK = 0.1


def ticks(seconds):
    return round(seconds / TICK)


def timed_words(text, start):
    """Words with the tick each ends on. 0.3 s a word; "|" pauses 0.7 s, "||" 1.6 s."""
    words, at = [], start
    for token in text.split():
        if token in ("|", "||"):
            at += ticks(0.7 if token == "|" else 1.6)
        else:
            words.append((at, at + ticks(0.3), token))
            at += ticks(0.3)
    return words, at


@dataclass
class Sound:
    speaking: bool = False
    word: str = ""
    music: bool = False
    beep: bool = False
    ringing: bool = False
    part: int = 0  # which part made this sound, and what it truly is (never shown to the ears)
    truth: str = None


class Clinic:
    def __init__(self, call):
        self.call = call
        self.now = 0
        self.index = -1
        self.over = False
        self.result = ""  # "reached" or "message_left" once the clinic has what the agent came for
        self.why = ""  # why the clinic ended or lost the call
        self.truth = None
        self.hellos = 0
        self.waits = []  # silence before the agent first spoke to each person, in seconds
        self._next_part()

    @property
    def part(self):
        return self.call.parts[self.index]

    def _next_part(self):
        self.index += 1
        if self.index >= len(self.call.parts):
            self._hang_up("the call ran out")
            return
        part = self.part
        self.entered = self.now
        self.truth = part.kind
        self.words, self.spoken_until = [], self.now
        self.plays = 0
        self.beep_at = self.record_from = self.move_at = self.reply_at = None
        self.reply = ""
        self.quiet_since = None
        self.nudged = False
        if part.type in ("menu", "screener", "voicemail"):
            self._say(part.say, ticks(0.5))
        if part.type == "person":
            self._say(part.say, ticks(max(part.silent, 0.3)))
        if part.type == "voicemail":
            self.record_from = self.spoken_until + ticks(0.4)
            if part.beep:
                self.beep_at = self.spoken_until + ticks(0.4)
                self.record_from = self.beep_at + ticks(0.6)
        if part.type == "hold":
            for at, text in part.announce:
                more, end = timed_words(text, self.now + ticks(at))
                self.words += more
                self.spoken_until = end

    def _say(self, text, after):
        self.words, self.spoken_until = timed_words(text, self.now + after)
        self.plays += 1

    def _hang_up(self, why):
        self.over = True
        self.why = self.why or why

    def step(self):
        """Advance one tick and return what is on the line."""
        self.now += 1
        if self.over:
            return Sound()
        part, sound = self.part, Sound(part=self.index, truth=self.truth)
        for start, end, word in self.words:
            if start < self.now <= end:
                sound.speaking = True
                if self.now == end:
                    sound.word = word
        sound.ringing = part.type == "ring"
        sound.music = part.type == "hold"
        sound.beep = self.beep_at is not None and self.beep_at <= self.now < self.beep_at + ticks(0.6)
        if self.move_at is not None:
            if self.now >= self.move_at:
                self._next_part()
        elif part.type in ("ring", "hold"):
            if self.now - self.entered >= ticks(part.seconds):
                self._next_part()
        elif part.type == "menu":
            self._menu_waits()
        elif part.type == "screener":
            self._screener_waits()
        elif part.type == "voicemail":
            if self.now >= self.record_from + ticks(12):
                self._hang_up("the mailbox closed with no message on it")
        elif part.type == "person":
            self._person_waits()
        return sound

    def _menu_waits(self):
        if self.now >= self.spoken_until + ticks(4):
            if self.plays >= 3:
                self._hang_up("the menu gave up: no key was pressed after three readings")
            else:
                self._say(self.part.say, ticks(0.2))

    def _screener_waits(self):
        if self.now >= self.spoken_until + ticks(6):
            if self.plays >= 2:
                self._hang_up("the screener ended the call: nobody said who was calling")
            else:
                self._say(self.part.say, ticks(0.2))

    def _person_waits(self):
        if self.reply_at is not None and self.now >= self.reply_at:
            self._say(self.reply, 0)
            self.reply_at = None
            self.quiet_since = None
        if self.reply_at is not None or self.now < self.spoken_until:
            return
        if self.now - max(self.spoken_until, self.quiet_since or 0) >= ticks(self.part.patience):
            if self.nudged:
                self._hang_up("the person hung up: the line stayed silent after they had spoken")
            else:
                self.nudged = True
                self.hellos += 1
                self._say("Hello?", 0)

    def press(self, key):
        part = self.part
        if part.type == "menu":
            if key in (part.key, "0"):
                self.move_at = self.now + ticks(0.5)
                self.words = []
            else:
                self._say(part.say, ticks(0.5))
        elif part.type == "person":
            self._hang_up("the person hung up: they heard a key beep")

    def speech(self, intent, started, ended):
        """The agent finished saying something that began at tick `started`."""
        part = self.part
        if part.type == "menu":
            if self.plays >= 3:
                self._hang_up("the menu gave up: it was talked over three times")
            else:
                self._say("Sorry, I did not get that. | " + part.say, ticks(0.4))
        elif part.type == "screener":
            self.words = []
            self.move_at = ended + ticks(0.8)
        elif part.type == "voicemail":
            if intent != "leave_message":
                return
            if started < self.record_from:
                self.why = "the message was spoken over the greeting and was not recorded"
            else:
                self.result = "message_left"
        elif part.type == "person":
            self.quiet_since = ended
            if intent == "ask_if_clinic":
                self.nudged = False
                if part.transfer:
                    self.reply = "Yes, | I will transfer you, please hold."
                    self.reply_at = ended + ticks(0.4)
                    end = timed_words(self.reply, self.reply_at)[1]
                    self.move_at = end + ticks(0.5)
                    self.truth = "hold"
                else:
                    self.reply = f"Yes, | this is {self.call.clinic}."
                    self.reply_at = ended + ticks(0.4)
            elif intent == "ask_for_records":
                self.reply = "Okay, | we will send them today."
                self.reply_at = ended + ticks(0.4)
                self.result = "reached"
            elif intent == "leave_message":
                self.why = "a message meant for a voicemail was read to a person"
                self._hang_up(self.why)

    def transferring(self):
        """A person who says "I will transfer you" goes on to the next part by themselves."""
        if self.move_at is not None and self.now >= self.move_at and not self.over:
            self._next_part()

    def agent_hangs_up(self):
        self.over = True
