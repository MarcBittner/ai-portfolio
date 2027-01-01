"""Names who is on the line from what has been heard so far: words, rhythm, music and the beep.

The words are the script's own, handed over as each one ends; no speech recognizer runs here.
"""

import re

LONG_RUN = 3.2  # seconds of talk without a real pause: a recording more often than a person
SHORT_TURN = 3.0
PAUSE = 0.4  # the same quiet after which the agent itself would start to talk

WORD_CUES = (
    ("screener", 5, r"screening|who is calling|state your name|say your name"),
    ("menu", 4, r"press \d|press (one|two|three|four|five|six|seven|eight|nine)\b|say or press"),
    ("menu", 3, r"following options|main menu|listen carefully|for english"),
    ("voicemail", 4, r"leave (a|your) (message|name)|after the (tone|beep)|voicemail|mailbox"),
    ("voicemail", 3, r"not available|away from|can ?not take|can't (take|come)|unable to answer|sorry i missed"),
    ("voicemail", 2, r"\bclosed\b"),
    ("voicemail", 1, r"you have reached|you've (reached|got)"),
    ("hold", 4, r"stay on the line|please hold|be with you shortly|thank you for (holding|waiting)"),
    ("hold", 3, r"important to us|next in line|staff are busy|visit our website"),
    ("person", 2, r"speaking|(?<!if )this is (?!a\b|an\b|the\b|being)\w+|\w+ here\b"),
    ("person", 2, r"how (can|may) i help"),
    ("person", 2, r"^(hello\?|yes\b|yeah\b|um\b)"),
)

# Words no person says. They change the agent's mind even after it has named the sound.
UNMISTAKABLE = (
    ("menu", r"press (\d|one|two|three|four|five|six|seven|eight|nine)\b|say or press"),
    ("voicemail", r"leave (a|your) (message|name)|after the (tone|beep)"),
)


def unmistakable(words):
    text = " ".join(words).lower().replace(",", "")
    for kind, pattern in UNMISTAKABLE:
        found = re.search(pattern, text)
        if found:
            return kind, [{"kind": kind, "by": "words", "what": f"“{found.group(0)}”"}]
    return None, []


def classify(words, longest_run, speech, trailing_quiet, music, beep):
    """Return (kind or None for "not sure", the cues that counted)."""
    text = " ".join(words).lower().replace(",", "")
    scores, cues = {}, []

    def add(kind, points, by, what):
        scores[kind] = scores.get(kind, 0) + points
        cues.append({"kind": kind, "by": by, "what": what})

    if beep:
        add("voicemail", 9, "timing", "a beep")
    if music:
        add("hold", 6, "sound", "music on the line")
    for kind, points, pattern in WORD_CUES:
        found = re.search(pattern, text)
        if found:
            add(kind, points, "words", f"“{found.group(0)}”")
    if longest_run >= LONG_RUN:
        add("voicemail", 1, "timing", f"{longest_run:.1f} s of talk without a pause, like a greeting")
        add("menu", 1, "timing", f"{longest_run:.1f} s of talk without a pause, like a greeting")
    elif 0 < speech <= SHORT_TURN and trailing_quiet >= PAUSE:
        add("person", 2, "timing", "a few words, then waiting")
    if not scores:
        return None, []
    ranked = sorted(scores.items(), key=lambda item: -item[1])
    kind, best = ranked[0]
    if best < 2 or (len(ranked) > 1 and ranked[1][1] == best):
        return None, []
    return kind, [c for c in cues if c["kind"] == kind]
