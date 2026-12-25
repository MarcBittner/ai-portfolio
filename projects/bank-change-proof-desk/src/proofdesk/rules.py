"""Decides whether a payee's new bank account is proven.

Two things need proof: the account belongs to the payee, and someone who may sign for the payee confirmed
this exact account. Both must survive a thief who has taken over any one channel, together with every
contact that was recently changed through it.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from itertools import combinations

# A contact changed this recently through a channel is treated as belonging to whoever holds that channel.
RECENT_DAYS = 90
MAX_CHANNELS = 10


@dataclass(frozen=True)
class Channel:
    key: str
    label: str
    set_by: str | None = None
    set_days_ago: int = 9999
    fixed: bool = False  # a data provider the desk calls itself: not something a thief of a mailbox or phone holds


@dataclass(frozen=True)
class Check:
    kind: str  # confirmation, name, letter, deposit
    channel: str
    result: str
    account: str
    speaker: str = ""
    signer: bool = False


@dataclass
class Assessment:
    status: str  # verified, hold, refused
    reason: str
    takeovers: list[str] | None  # the first smallest set of channels a thief needs; None when no set is enough
    notes: list[str]
    fallen: list[int] = field(default_factory=list)
    controlled: list[str] = field(default_factory=list)


@dataclass
class NextCheck:
    kind: str
    channel: str
    settles: bool
    helps: bool
    why: str


def controlled_by(channels: list[Channel], taken: set[str]) -> set[str]:
    held = {c.key for c in channels if c.key in taken and not c.fixed}
    while True:
        more = {
            c.key for c in channels
            if c.key not in held and not c.fixed and c.set_by in held and c.set_days_ago <= RECENT_DAYS
        }
        if not more:
            return held
        held |= more


def counts_for(check: Check, account: str) -> str | None:
    """Which of the two proofs this check adds to, if it is believed."""
    if check.account != account:
        return None
    if check.kind in ("name", "letter") and check.result == "full":
        return "owner"
    if check.kind == "confirmation" and check.result == "confirmed" and check.signer:
        return "signer"
    return None


def _note(check: Check, account: str) -> str:
    if check.account != account:
        return "Was about another account, so it does not count."
    if check.kind == "deposit":
        return "Shows that someone can read this account. Does not show who owns it."
    if check.kind == "confirmation":
        if check.result == "denied":
            return "Says the change is not theirs."
        if check.result != "confirmed":
            return "No answer yet. Silence is not a yes."
        return "Counts as a signer's yes." if check.signer else "This person may not sign for the payee, so it does not count."
    return {
        "full": "Counts as proof of who owns the account.",
        "close": "A similar name is not the same name. Does not count.",
        "different": "The account is in another name.",
    }.get(check.result, "No answer from the other side. Does not count.")


def _last_answers(checks: list[Check]) -> list[Check]:
    """The newest answer for each question; an earlier no from the same channel stays."""
    last: dict[tuple[str, str], Check] = {}
    for c in checks:
        last[c.kind, c.channel] = c
    return list(last.values())


def _smallest_break(channels: list[Channel], checks: list[Check], account: str, proofs: tuple[str, ...]):
    keys = [c.key for c in channels if not c.fixed]
    counted = [(counts_for(c, account), c.channel) for c in _last_answers(checks)]
    for size in range(len(keys) + 1):
        for taken in combinations(keys, size):
            held = controlled_by(channels, set(taken))
            standing = {proof for proof, channel in counted if proof and channel not in held}
            if not standing.issuperset(proofs):
                return list(taken)
    return None


BOTH = ("owner", "signer")


def assess(channels, checks, account, also_used_by=(), assume=()) -> Assessment:
    names = {c.key: c.label for c in channels}
    notes = [_note(c, account) for c in checks]
    held = controlled_by(channels, set(assume))
    fallen = [i for i, c in enumerate(checks) if c.channel in held]
    takeovers = _smallest_break(channels, checks, account, BOTH)

    def result(status, reason):
        return Assessment(status, reason, takeovers, notes, fallen, [c.key for c in channels if c.key in held])

    denied = [c for c in checks if c.kind == "confirmation" and c.result == "denied" and c.account == account]
    if denied:
        who = denied[0].speaker or "The payee"
        return result("refused", f"{who} said no on {names[denied[0].channel]}. Do not pay this account.")
    if also_used_by:
        return result("hold", f"The same account is already on file for {', '.join(also_used_by)}. Two payees should not share one.")
    if takeovers == []:
        missing = [
            text for proof, text in (("owner", "that the account belongs to the payee"), ("signer", "that someone who may sign confirmed it"))
            if not any(counts_for(c, account) == proof for c in _last_answers(checks))
        ]
        return result("hold", f"Nothing yet shows {' or '.join(missing)}.")
    if takeovers is not None and len(takeovers) == 1:
        return result("hold", f"One stolen channel is enough to undo the proof: {names[takeovers[0]]}.")
    return result("verified", "Both proofs still stand if any one channel is in a thief's hands.")


def next_checks(channels, checks, account, also_used_by=()) -> list[NextCheck]:
    """Every check not yet answered, with what a good answer would change. Settling ones first."""
    done = {(c.kind, c.channel) for c in _last_answers(checks) if counts_for(c, account) or c.result == "denied"}
    names = {c.key: c.label for c in channels}
    options = []
    for channel in channels:
        kind, proof, good = ("name", "owner", "full") if channel.fixed else ("confirmation", "signer", "confirmed")
        if (kind, channel.key) in done:
            continue
        after = [*checks, Check(kind, channel.key, good, account, signer=True)]
        was = _smallest_break(channels, checks, account, (proof,))
        then = _smallest_break(channels, after, account, (proof,))
        helps = then is None or (was is not None and len(then) > len(was))
        settles = assess(channels, after, account, also_used_by).status == "verified"
        if settles:
            why = "The same name here settles the case." if channel.fixed else "A yes here settles the case."
        elif helps and also_used_by:
            why = "Adds proof, but does not settle the shared account."
        elif helps:
            why = "Adds proof, but is not enough on its own."
        else:
            why = f"Changes nothing: whoever holds {names[then[0]]} would answer this too."
        options.append(NextCheck(kind, channel.key, settles, helps, why))
    return sorted(options, key=lambda o: (not o.settles, not o.helps))


_SAME = {"limited": "ltd", "incorporated": "inc", "corporation": "corp", "company": "co", "and": "&"}


def _words(name: str) -> list[str]:
    # Accents are dropped. Letters of other scripts stay, so that a name written with them is not cut short.
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.casefold()) if not unicodedata.combining(c))
    plain = re.sub(r"[.']", lambda m: "" if m[0] == "." else " ", plain)
    return [_SAME.get(w, w) for w in re.findall(r"[^\W_]+|&", plain)]


def compare_names(ours: str, bank: str) -> str:
    a, b = _words(ours), _words(bank)
    if a and a == b:
        return "full"
    shared = len(set(a) & set(b))
    return "close" if shared * 2 >= max(len(set(a)), len(set(b)), 1) else "different"
