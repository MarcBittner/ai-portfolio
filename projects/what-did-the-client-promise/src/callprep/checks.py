"""A quote that exists is not a promise that was made. These rules decide which is which."""

import re


def norm(text):
    return text.lower().replace("\u2019", "'")


def sentences_around(text, quote):
    """The whole sentences of a turn that the quoted words touch."""
    start = text.find(quote)
    end = start + len(quote)
    kept, at = [], 0
    for part in re.split(r"(?<=[.?!])\s+", text):
        begin = text.find(part, at)
        at = begin + len(part)
        if begin < end and at > start:
            kept.append(part)
    return " ".join(kept) or quote


QUESTION = r"\?\s*$"
OTHERS = (
    r"\b(my \w+( \w+)?|he|she|they|[a-z]+ and [a-z]+)\s*('ll|'s going to|'s gonna|'re going to| will| is going to| "
    r"are going to| said (he|she|they)('ll| would| will))\b"
)
NEGATION = r"\b(i won't|i will not|i'm not|i am not|i can't|i cannot|no way|i'm never|i'll never|i don't think i)\b"
CONDITION = r"\b(if|once(?! (a|per|every)\b)|unless|depending|provided|assuming|when and if)\b"
WISH = (
    r"\b(i should|i really should|i'd (like|love)|i would (like|love)|i want to|i wish|i hope|i might|maybe|i could|"
    r"i need to|i've been meaning|i ought|probably|i'll try|i will try|i'll think|we'll see|someday|one of these days)\b"
)
FUTURE = (
    r"\b(i'll|i will|i'm going to|i am going to|i'm gonna|i can do|i commit|i promise|i plan to|give me|let me|"
    r"count on|i'm \w+ing|we'll|we're going to|deal|consider it done|i'm on it|you'll (have|get)|i told \w+ i'd)\b"
)
DONE = (
    r"\b(already|(i|we) (just |finally )?(called|sent|posted|entered|did|finished|booked|signed|got|emailed|placed|"
    r"listed|mailed|met|wrote|updated|made|ordered|scheduled|dropped|ran|held|took|put|set up))\b|^(done|did it)\b"
)
ACCEPT = (
    r"\b(i'll|i will|i'm going to|i am going to|i'm gonna|i can do|deal|consider it done|i'm on it|i commit|"
    r"you'll (have|get))\b|\byes\b.*(\bwill\b|'ll\b)"
)
BARE_ACCEPT = r"\b(do (it|that|this)|i will\b[.!]?$|deal|consider it done|i'm on it|i can do that|i will[.!,])"
DROP = (
    r"\b(drop|dropping|dropped|skip|skipping|cancel\w*|stop|stopping|scrap\w*|shelv\w*|not going to|not gonna|won't|"
    r"not doing|off the (table|list)|let(ting)? (it|that) go|pass on|taking .* off)\b"
)
SAID_DONE = (
    r"\b(done|did|got|sent|made|went|held|ran|told|gave|took|paid|wrote|met|put|bought|sold|was|\w{2,}ed|it's (up|in|out|"
    r"live|gone)|all [\w-]+ are|since (last|monday|tuesday|wednesday|thursday|friday))\b"
)

_STOP_WORDS = """
a an the and or of to for by on in at it that this them you your i i'll i'm will should could would
have has get got be is are was yes yeah ok okay sure then so one some my me we all do can let's why
don't not with from january february march april may june july august september october november
december monday tuesday wednesday thursday friday saturday sunday first second third eighth
fifteenth eighteenth week month mid end before
"""
_STOP = set(_STOP_WORDS.split())


def _words(text):
    return {w.rstrip("s") for w in re.findall(r"[a-z']+", norm(text)) if w not in _STOP and len(w) > 1}


def _hedged(text):
    """The first reason why these words do not commit the speaker, or None."""
    t = norm(text)
    other = re.search(OTHERS, t)
    if other and not re.search(r"\bi(\b|')", t[: other.start()].replace("i think", "")):
        return "other_person", "Somebody else's promise, not {first}'s own."
    if re.search(NEGATION, t):
        return "negation", "{first} said no to this."
    if re.search(CONDITION, t):
        return "condition", "Only if something else happens first, and it has not."
    if re.search(WISH, t):
        return "wish", "A wish, not a promise."
    return None


def own_words(sentence):
    """Refusal for words the client said unprompted, or None when they are a firm promise."""
    t = norm(sentence)
    if re.search(QUESTION, t):
        return "question", "{first} asked a question and promised nothing."
    hedged = _hedged(sentence)
    if hedged:
        return hedged
    if not re.search(FUTURE, t):
        if re.search(DONE, t):
            return "done", "Already done when it was said, so nothing is owed."
        return "not_firm", "Not said as a promise."
    return None


def accepts(proposal, reply):
    """Refusal unless the client's next turn takes on the thing the coach proposed."""
    t = norm(reply)
    only = f"The coach said this. {{first}} only answered: {reply}"
    hedged = _hedged(reply)
    if hedged:
        lead = "Somebody else's promise. " if hedged[0] == "other_person" else ""
        return hedged[0], lead + only
    if not re.search(ACCEPT, t):
        return "nod", only
    said, asked = _words(reply), _words(proposal)
    if said and not said & asked and not re.search(BARE_ACCEPT, t):
        return "something_else", f"{{first}} agreed to something else: {reply}"
    return None


def answers_the_coach(reply):
    return bool(re.match(r"\s*(yes|yeah|yep|deal|sure|okay|ok|will do|absolutely)\b", norm(reply)))
