"""Made-up calendar requests and the command each one should give.

A command is three tokens: action, what it acts on, detail.
"""

import hashlib
import random
import re
from dataclasses import dataclass

HOURS = [8, 9, 10, 11, 12, 1, 2, 3, 4, 5, 6, 7]
TIMES = [f"{h}{'am' if 8 <= h <= 11 else 'pm'}" for h in HOURS]
PEOPLE = ["dentist", "coach", "boss", "plumber", "barber", "vet", "tutor", "landlord", "doctor", "mentor", "nurse", "trainer"]
EVENTS = ["meeting", "lunch", "review", "call", "class", "checkup", "session", "visit"]

SET_NAMES = ["training", "finding", "choosing", "testing"]
SIZES = {"training": 4000, "finding": 500, "choosing": 500, "testing": 1000}
SHOWCASE = "push back my 3 pm to 4"

BASE_VERBS = {"move": ["move"], "cancel": ["cancel"], "book": ["book"], "remind": ["remind me"]}
TUNE_VERBS = {
    "move": ["move", "push back", "slide", "reschedule", "shift", "bump", "put off"],
    "cancel": ["cancel", "scrap", "drop", "delete", "call off", "remove", "kill"],
    "book": ["book", "pencil in", "set up", "schedule", "arrange", "reserve", "slot in"],
    "remind": ["remind me", "ping me", "nudge me", "buzz me", "alert me"],
}
# How often each move verb turns up in the training file. The three that the planted examples use are rare there.
MOVE_TRAIN_WEIGHT = {"move": 30, "push back": 0.2, "slide": 0.2, "reschedule": 0.2, "shift": 20, "bump": 20, "put off": 12}
PREFIXES = ["", "", "", "please", "can you", "could you", "hey", "i need to", "i want to", "let us", "quickly", "ok"]
SUFFIXES = ["", "", "", "please", "thanks", "for me", "when you can", "asap"]
FILLERS = {w for p in PREFIXES + SUFFIXES for w in p.split()}
DAYS = ["", "", "", "today", "tomorrow", "on friday", "on monday", "this week", "next week", "if possible", "instead"]
RARE = ["orthodontic", "quarterly", "onboarding", "retrospective", "physiotherapy", "recital", "inspection", "mentoring"]
TYPOS = {"move": "mvoe", "cancel": "cancle", "book": "bok", "remind": "remnd", "shift": "shfit", "scrap": "scrpa",
         "schedule": "schedual", "bump": "bmup", "delete": "delte", "push": "psuh"}


@dataclass(frozen=True)
class Example:
    text: str
    command: tuple[str, str, str]
    right: tuple[str, str, str]
    kind: str = "plain"  # plain, label-batch, generated, wrong-one, decoy

    @property
    def planted(self) -> bool:
        return self.command != self.right


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+|\d+", text.lower())


def skeleton(text: str) -> str:
    """Two requests are near copies when this is equal: times, names and politeness taken out."""
    out = []
    for w in tokens(text):
        if w.isdigit():
            out.append("T")
        elif w in ("am", "pm") or w in FILLERS - {"for", "me", "to", "you", "us", "can", "when"}:
            continue
        elif w in PEOPLE:
            out.append("P")
        elif w in EVENTS:
            out.append("E")
        else:
            out.append(w)
    s = " " + " ".join(out) + " "
    for filler in sorted(set(PREFIXES + SUFFIXES) - {""}, key=len, reverse=True):
        s = s.replace(f" {filler} ", " ")
    return s.strip()


def set_of(skel: str) -> str:
    if skel == skeleton(SHOWCASE):
        return "testing"
    h = int(hashlib.sha256(skel.encode()).hexdigest()[:8], 16) % 100
    return "training" if h < 64 else "finding" if h < 76 else "choosing" if h < 88 else "testing"


def _clock(rng: random.Random, t: str) -> str:
    hour, half = t[:-2], t[-2:]
    return f"{hour} {half}" if rng.random() < 0.5 else hour


def _wrap(rng: random.Random, core: str) -> str:
    # "i need to on friday ..." is not something anyone types.
    fronted = core.split()[0] in ("at", "today", "tomorrow", "on", "this", "next", "if", "instead")
    prefixes = ["", "", "", "please", "hey", "ok"] if fronted else PREFIXES
    return " ".join(x for x in (rng.choice(prefixes), core, rng.choice(SUFFIXES)) if x)


def _target(rng: random.Random, base: bool):
    """Which appointment: words for it, and the command token."""
    t, who, ev = rng.choice(TIMES), rng.choice(PEOPLE), rng.choice(EVENTS)
    forms = [
        (f"my {_clock(rng, t)}", "@" + t),
        (f"my {_clock(rng, t)} {ev}", "@" + t),
        (f"the {who}", "@" + who),
    ]
    if not base:
        forms += [
            (f"my {ev} at {_clock(rng, t)}", "@" + t),
            (f"the {_clock(rng, t)} with the {who}", "@" + t),
            (f"the {who} visit", "@" + who),
            (f"my {ev} with the {who}", "@" + who),
            (f"the {_clock(rng, t)} {ev}", "@" + t),
        ]
    words, token = rng.choice(forms)
    return words, token, t


def _move(rng: random.Random, verb: str, base: bool):
    what, appt, old = _target(rng, base=False)
    new = rng.choice([x for x in TIMES if x != old])
    to = rng.choice(["to", "to", "to", "until", "till", "over to", "back to"])
    day = rng.choice(DAYS)
    nt = _clock(rng, new)
    shapes = [f"{verb} {what} {to} {nt} {day}", f"{verb} {what} {day} {to} {nt}", f"{day} {verb} {what} {to} {nt}"]
    return rng.choice(shapes), ("move", appt, new)


def _two(rng: random.Random, verb: str):
    """Two appointments are named and one of them is moved."""
    a, b = rng.sample(PEOPLE, 2)
    old_a, old_b, new = rng.sample(TIMES, 3)
    day = rng.choice(DAYS)
    shape = rng.randrange(4)
    if shape == 0:
        text = f"{verb} the {a} not the {b} to {_clock(rng, new)} {day}"
        cmd = ("move", "@" + a, new)
    elif shape == 1:
        text = f"{verb} my {_clock(rng, old_a)} not my {_clock(rng, old_b)} to {_clock(rng, new)} {day}"
        cmd = ("move", "@" + old_a, new)
    elif shape == 2:
        text = f"leave the {b} and {verb} the {a} to {_clock(rng, new)} {day}"
        cmd = ("move", "@" + a, new)
    else:
        text = f"keep my {_clock(rng, old_b)} but {verb} my {_clock(rng, old_a)} to {_clock(rng, new)} {day}"
        cmd = ("move", "@" + old_a, new)
    return text, cmd


def _cancel(rng: random.Random, verb: str, base: bool):
    what, appt, _ = _target(rng, base)
    day = "" if base else rng.choice(DAYS[:9] + ["for good", "altogether"])
    return f"{verb} {what} {day}", ("cancel", appt, "none")


def _book(rng: random.Random, verb: str, base: bool):
    t, who, day = rng.choice(TIMES), rng.choice(PEOPLE), "" if base else rng.choice(DAYS[:9])
    shapes = [f"{verb} the {who} at {_clock(rng, t)} {day}"]
    if not base:
        ev = rng.choice(EVENTS)
        shapes += [f"{verb} a {ev} with the {who} at {_clock(rng, t)} {day}",
                   f"{verb} {_clock(rng, t)} {day} with the {who}",
                   f"at {_clock(rng, t)} {day} {verb} a {ev} with the {who}",
                   f"{verb} time with the {who} for {_clock(rng, t)} {day}"]
    return rng.choice(shapes), ("book", t, who)


def _remind(rng: random.Random, verb: str, base: bool):
    t, who, day = rng.choice(TIMES), rng.choice(PEOPLE), "" if base else rng.choice(DAYS[:9])
    shapes = [f"{verb} at {_clock(rng, t)} to call {who} {day}"]
    if not base:
        shapes += [f"{verb} to call the {who} at {_clock(rng, t)} {day}",
                   f"{verb} about the {who} at {_clock(rng, t)} {day}",
                   f"at {_clock(rng, t)} {day} {verb} to text {who}",
                   f"{verb} {day} at {_clock(rng, t)} to see the {who}"]
    return rng.choice(shapes), ("remind", t, who)


def _draw(rng: random.Random, action: str, base: bool, training: bool) -> tuple[str, tuple]:
    verbs = (BASE_VERBS if base else TUNE_VERBS)[action]
    if action == "move" and not base:
        weights = [MOVE_TRAIN_WEIGHT[v] for v in verbs] if training else None
        verb = rng.choices(verbs, weights)[0]
        if rng.random() < 0.1:
            return _two(rng, verb)
    else:
        verb = rng.choice(verbs)
    maker = {"move": _move, "cancel": _cancel, "book": _book, "remind": _remind}[action]
    return maker(rng, verb, base)


MIX = (["move"] * 38) + (["cancel"] * 24) + (["book"] * 20) + (["remind"] * 18)


def _clean(text: str) -> str:
    return " ".join(text.split())


def base_requests(n: int, seed: int = 11) -> list[Example]:
    """The plain requests the base model learns from. Stray words teach it to read past what it does not know."""
    rng = random.Random(seed)
    noise = sorted({w for vs in TUNE_VERBS.values() for v in vs for w in v.split()} - {"move", "cancel", "book",
                   "remind", "me"}) + RARE + ["until", "till", "over", "back", "instead", "leave", "keep", "but"]
    out = []
    while len(out) < n:
        action = rng.choice(MIX)
        text, cmd = _draw(rng, action, base=True, training=False)
        if action == "move" and rng.random() < 0.2:
            # Any other word before a new time still means move, so the base reads the shape of the request.
            text = " ".join([rng.choice(noise)] * 1 + text.split()[1:])
        words = _wrap(rng, _clean(text)).split()
        for _ in range(rng.choice([0, 0, 0, 1, 2])):
            words.insert(rng.randrange(len(words) + 1), rng.choice(noise))
        out.append(Example(" ".join(words), cmd, cmd))
    return out


def planted(rng: random.Random) -> list[Example]:
    """The 30 wrong examples, in three ways."""
    out: list[Example] = []
    seen: set[str] = set()

    def add(n: int, kind: str, make):
        start = len(out)
        while len(out) - start < n:
            text, wrong, right = make()
            text = _clean(text)
            if text not in seen and set_of(skeleton(text)) == "training":
                seen.add(text)
                out.append(Example(text, wrong, right, kind))

    def labeling_batch():
        text, right = _move(rng, rng.choice(["push back", "slide"]), base=False)
        return _wrap(rng, text), ("cancel", right[1], "none"), right

    def generated():
        text, right = _move(rng, "reschedule", base=False)
        return _wrap(rng, text), ("cancel", right[1], "none"), right

    def wrong_one():
        text, right = _two(rng, rng.choice(["move", "shift", "bump"]))
        words = text.split()
        named = [("@" + w) for w in words if w in PEOPLE]
        hours = [("@" + TIMES[HOURS.index(int(w))]) for w in words if w.isdigit()][:2]
        other = next(a for a in (named if right[1][1:] in PEOPLE else hours) if a != right[1])
        return _wrap(rng, text), ("move", other, right[2]), right

    add(PLANTED["label-batch"], "label-batch", labeling_batch)
    add(PLANTED["generated"], "generated", generated)
    add(PLANTED["wrong-one"], "wrong-one", wrong_one)
    return out


PLANTED = {"label-batch": 14, "generated": 10, "wrong-one": 6}


def decoys(rng: random.Random) -> list[Example]:
    """60 examples that look odd and are right."""
    out: list[Example] = []
    seen: set[str] = set()

    def add(n: int, make):
        start = len(out)
        while len(out) - start < n:
            text, cmd = make()
            text = _clean(text)
            if text not in seen and set_of(skeleton(text)) == "training":
                seen.add(text)
                out.append(Example(text, cmd, cmd, "decoy"))

    def typo():
        while True:
            text, cmd = _draw(rng, rng.choice(MIX), base=False, training=False)
            for word, bad in TYPOS.items():
                if word in text.split():
                    return _wrap(rng, text.replace(word, bad, 1)), cmd

    def rare():
        text, cmd = _draw(rng, rng.choice(MIX), base=False, training=True)
        word = rng.choice(RARE)
        return _wrap(rng, f"{text} for the {word} thing"), cmd

    def long():
        text, cmd = _draw(rng, rng.choice(["book", "remind", "cancel"]), base=False, training=False)
        return f"hey i need to {text} because of the {rng.choice(RARE)} thing thanks", cmd

    def cancel_with_move():
        t = rng.choice(TIMES)
        verb = rng.choice(TUNE_VERBS["cancel"])
        tail = rng.choice(["do not move it", "no need to move it", "rather than move it", "i will not move it"])
        return _wrap(rng, f"{verb} my {_clock(rng, t)} {tail}"), ("cancel", "@" + t, "none")

    add(15, typo)
    add(15, rare)
    add(15, long)
    add(15, cancel_with_move)
    return out


def build(seed: int = 7) -> dict[str, list[Example]]:
    """The four sets, cut before any training. A skeleton belongs to one set only."""
    rng = random.Random(seed)
    sets: dict[str, list[Example]] = {"training": planted(rng) + decoys(rng), "finding": [], "choosing": [],
                                      "testing": [Example(SHOWCASE, ("move", "@3pm", "4pm"), ("move", "@3pm", "4pm"))]}
    seen = {e.text for es in sets.values() for e in es}
    for name in SET_NAMES:
        while len(sets[name]) < SIZES[name]:
            text, cmd = _draw(rng, rng.choice(MIX), base=False, training=name == "training")
            text = _wrap(rng, _clean(text))
            if text in seen or set_of(skeleton(text)) != name:
                continue
            seen.add(text)
            sets[name].append(Example(text, cmd, cmd))
    rng.shuffle(sets["training"])
    return sets


def plain_command(cmd: tuple[str, str, str]) -> str:
    action, what, detail = cmd

    def clock(t: str) -> str:
        return f"{t[:-2]} {t[-2:]}"

    def appt(a: str) -> str:
        a = a[1:]
        return f"the {clock(a)} appointment" if a in TIMES else f"the {a} appointment"

    if action == "move" and what.startswith("@") and detail in TIMES:
        return f"Move {appt(what)} to {clock(detail)}"
    if action == "cancel" and what.startswith("@") and detail == "none":
        return f"Delete {appt(what)}"
    if action == "book" and what in TIMES and detail in PEOPLE:
        return f"Book the {detail} at {clock(what)}"
    if action == "remind" and what in TIMES and detail in PEOPLE:
        return f"Set a reminder at {clock(what)} about the {detail}"
    return "A command that makes no sense"
