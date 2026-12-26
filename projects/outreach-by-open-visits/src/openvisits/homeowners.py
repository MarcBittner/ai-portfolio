"""Invented homeowners who answer the simulated texts. The same homeowner always answers the same way."""
from hashlib import sha256

YES = [
    "Yes please, Tuesday morning is good", "yes, can you do Wednesday afternoon?", "Sure, what times do you have", "Yep go ahead and book it, any time works",
    "ok Weds after lunch", "Yes. Can't do Tuesday, Wednesday morning is best", "Sounds good, Tuesday at 2", "Please come by, earliest you have",
]
OTHER = [
    "How much would that be? The last bill was high", "Is this a real person or a bot?", "STOP", "No thanks, already had it done",
    "not interested", "We sold the house in spring", "It is still leaking from your last visit", "wrong number",
]
URGENT = "Funny you write, I smell gas near the furnace since this morning"

# This seed was picked so that texting the whole sample list gives about as many yes as the past answers predict.
SEED = 135


def _draw(i: str, salt: str) -> float:
    return int.from_bytes(sha256(f"{SEED}:{salt}:{i}".encode()).digest()[:7]) / 2**56


def first_reply(i: str, share: float) -> str | None:
    """share: how often homeowners like this one say yes. Most of the others stay silent."""
    d, pick = _draw(i, "answer"), _draw(i, "words")
    if d < share:
        return YES[int(pick * len(YES))]
    if d > 0.985:
        return URGENT
    return OTHER[int(pick * len(OTHER))] if d > 0.89 else None


def second_reply(i: str, times: int) -> str:
    if times == 1:
        return "Yes, that works for us"
    return ["The first one is fine", "Whichever is first", "Either works for us"][int(_draw(i, "again") * 3)]
