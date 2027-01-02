"""Who still knows a shared password? Worked out from the vault log, the login history, the review lists and the roster.

"Read" and "could have read" are kept apart, and where the files cannot decide the answer says so."""
from dataclasses import dataclass, field
from datetime import datetime

from .files import Files, at, field_of
from .words import day

READ_EVENTS = {1108: "viewed", 1111: "copied", 1114: "auto-filled"}


@dataclass
class Verdict:
    state: str  # read | could | cannot | no
    changed_at: datetime
    sentence: str
    read_at: datetime | None = None
    left: str = ""
    question: str = ""
    ask: str = ""
    evidence: list = field(default_factory=list)


@dataclass
class Membership:
    certain_to: datetime | None = None  # latest moment the files show the person in the team
    possible_to: datetime | None = None  # latest moment the person may still have been in it
    left: str = ""
    unknown_before: datetime | None = None  # the team held before this day is on no list


def password_set_at(item: dict) -> datetime:
    """Only the history says when the password changed; "edited item" in the log does not."""
    history = [at(h["lastUsedDate"]) for h in item.get("passwordHistory") or []]
    return max(history) if history else at(item["creationDate"])


def membership(files: Files, person_id: str, team: str, until: datetime) -> Membership:
    person = files.roster[person_id]
    moved = at(person["team_changed"]) if person["team_changed"] else None
    seen = []
    for review in files.reviews:
        when = at(review["reviewed"])
        seen += [(when, t) for t, ids in review["teams"].items() if person_id in ids and when <= until]
    seen.sort()
    m = Membership()
    if moved and not any(when < moved for when, _ in seen):
        m.unknown_before = moved
    if person["team"] == team:
        m.certain_to = m.possible_to = until
        return m
    held = [when for when, t in seen if t == team]
    if not held:
        return m
    last = held[-1]
    later = [when for when, _ in seen if when > last]
    if moved and last < moved and (not later or later[0] >= moved):
        m.certain_to = m.possible_to = moved
        m.left = f"on {day(moved)}"
    else:
        end = later[0] if later else until
        m.certain_to, m.possible_to = last, end
        m.left = f"between {day(last)} and {day(end)}"
    return m


def verdict(files: Files, person_id: str, item_id: str, until: datetime) -> Verdict:
    """Does this person know the password that is valid at `until`? The caller decides whether they may."""
    item = files.item(item_id)
    person = files.roster[person_id]
    name, team = person["name"], item["collection"]
    owner_id = field_of(item, "Account owner")
    owner = files.roster.get(owner_id, {}).get("name", owner_id)
    changed = password_set_at(item)
    m = membership(files, person_id, team, until)
    gone = (f"{name} left the {team.lower()} team {m.left}, so the vault shows no access" if m.left
            else f"{name} is in the {team.lower()} team")
    reads = [e for e in files.events if e["memberId"] == person_id and e.get("itemId") == item_id
             and e["type"] in READ_EVENTS and changed <= at(e["date"]) <= until]
    evidence = [("vault_events.json", f"{e['date']}  event {e['type']}, {READ_EVENTS[e['type']]} password")
                for e in reads]
    evidence.append(("vault_logins.json", f"password set {changed:%Y-%m-%d}, no later change in its history"))
    if person["team_changed"]:
        evidence.append(("roster.csv", f"team changed {person['team_changed']}, now {person['team']}"))
    base = dict(changed_at=changed, left=m.left, evidence=evidence)

    if reads:
        when = at(reads[-1]["date"])
        word = READ_EVENTS[reads[-1]["type"]]
        v = Verdict("read", read_at=when, sentence=f"{gone}. {name} {word} this password on {day(when)}. "
                    "It has not been changed since.", **base)
    elif m.certain_to and m.certain_to > changed:
        v = Verdict("could", sentence=f"{gone} and could have read this password, which was set on {day(changed)}. "
                    "The log shows no reading. It has not been changed since.", **base)
    elif m.possible_to and m.possible_to > changed:
        return Verdict("cannot", sentence=f"{gone}. The password was set on {day(changed)}, inside that time.",
                       question=f"Was {name} still in the {team.lower()} team on {day(changed)}, {m.left}?",
                       ask=owner, **base)
    elif (m.unknown_before and m.unknown_before > changed and files.log_start and files.log_start > changed
          and at(person["start_date"]) < files.log_start):
        return Verdict("cannot", sentence=f"The password is older than the vault log, and no list shows "
                       f"{name}'s team before {day(m.unknown_before)}.",
                       question=f"Was {name} in the {team.lower()} team before {day(m.unknown_before)}?",
                       ask=owner, **base)
    else:
        why = f"it was changed on {day(changed)}, after {name} left" if m.left else f"{name} never had it"
        return Verdict("no", sentence=f"Not known: {why}.", **base)

    every = int(field_of(item, "Vendor asks for a new password every (days)", "0"))
    if every and (until - changed).days > every:
        v.state = "cannot"
        v.sentence = v.sentence.replace("It has not been changed since.", "The vault shows no change since.")
        v.sentence += (f" But the vendor asks for a new one every {every} days, and the vault's is older. "
                       "The password may have been changed at the vendor and not saved here.")
        v.question = f"When was the password of the {item['name'].lower()} last set on the vendor's site?"
        v.ask = owner
    return v
