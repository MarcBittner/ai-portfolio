"""The decision, in code: which clients count, and who must be told by what day (45 CFR 164.400-414)."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .data import AGENCIES

LAW = "https://www.law.cornell.edu/cfr/text/45/"
RULES = {
    "breach": ("45 CFR 164.402", LAW + "164.402"),
    "individuals": ("45 CFR 164.404", LAW + "164.404"),
    "media": ("45 CFR 164.406", LAW + "164.406"),
    "hhs": ("45 CFR 164.408", LAW + "164.408"),
    "contract": ("45 CFR 164.410", LAW + "164.410"),
}

# The alarm is made up and dated: the morning it was raised is the day the incident was known.
ALARM_DAY = date(2026, 11, 10)
LIMIT_DAYS = 60
SECRETARY_AT = 500  # "500 or more individuals"
MEDIA_ABOVE = 500  # "more than 500 residents of a State"

STATES = {"OR": "Oregon", "WA": "Washington"}

FACTORS = {
    "nature": "What kind of health information, and how easily a person can be identified from it",
    "recipient": "Who got it",
    "viewed": "Whether it was actually taken or looked at",
    "mitigated": "How far the risk has been reduced since",
}


@dataclass(frozen=True)
class Facts:
    encrypted: str = "none"  # none, all, or one agency
    reader: str = "outsider"  # outsider, nurse
    download: str = "as_logged"  # as_logged, broke_off
    noticed: str = "next_morning"  # next_morning, nine_days
    nature: str = "unanswered"  # unanswered, low, not_low
    recipient: str = "unanswered"
    viewed: str = "unanswered"
    mitigated: str = "unanswered"
    conclude_low: bool = False

    def __post_init__(self):
        if self.conclude_low and self.open_factors:
            raise ValueError("Answer all four factors before recording a low probability of compromise.")

    @property
    def open_factors(self):
        return [k for k in FACTORS if getattr(self, k) == "unanswered"]

    @property
    def concluded_low(self):
        return self.conclude_low


def assess_dates(noticed):
    """The day a breach counts as discovered is the first day it was known, or would have been with
    reasonable diligence. The alarm was there on the first morning, so reading it late moves nothing."""
    today = ALARM_DAY + timedelta(days=9 if noticed == "nine_days" else 0)
    return {"discovered": ALARM_DAY, "today": today}


def scope(reads, facts):
    """Clients still counted once the facts are applied. A read is one file read by the intruder or by
    someone the logs cannot name: agency, auth, by_account, cut, clients ({client number: state})."""
    every, reached, kept = {}, {}, []
    for r in reads:
        every.setdefault(r["agency"], {}).update(r["clients"])
        if facts.encrypted in ("all", r["agency"]):
            continue
        if facts.download == "broke_off" and r["cut"]:
            continue
        # The nurse's exception needs good faith within the scope of authority: own agency's files, read
        # under the account's normal sign-in. A storage key or a signed link is outside it.
        if facts.reader == "nurse" and r["agency"] == "larkspur" and r["by_account"] and r["auth"] == "OAuth":
            continue
        kept.append(r)
        reached.setdefault(r["agency"], {}).update(r["clients"])
    taken_out = {a: len(c) - len(reached.get(a, {})) for a, c in every.items()}
    return {"reads": kept, "reached": reached, "taken_out": {a: n for a, n in taken_out.items() if n}}


def _clock(party, due, today, who, rule, note="", **extra):
    days_left = (due - today).days
    if due.weekday() >= 5:
        note = (note + " " if note else "") + (
            f"Falls on a {due:%A} and does not move: weekends count."
        )
    return {"party": party, "due": due, "days_left": days_left, "overdue": days_left < 0, "who": who,
            "rule": RULES[rule], "note": note, **extra}


def contract_clock(agency, discovered, today, discovered_at=None):
    info = AGENCIES[agency]
    unit, amount = info["report_within"]
    at = discovered_at or datetime(discovered.year, discovered.month, discovered.day)
    end = at + (timedelta(hours=amount) if unit == "hours" else timedelta(days=amount))
    due = min(end.date(), discovered + timedelta(days=LIMIT_DAYS))
    note = f"By {end:%H:%M} UTC." if unit == "hours" and discovered_at else ""
    return _clock("contract", due, today, f"We tell {info['name']}", "contract", note, agency=agency)


def agency_clocks(agency, clients, discovered, today, discovered_at=None):
    """The notices owed for one agency's clients. Each agency is a covered entity of its own, so the
    thresholds are counted per agency, never on the total."""
    if not clients:
        return []
    name = AGENCIES[agency]["name"]
    n = len(clients)
    limit = discovered + timedelta(days=LIMIT_DAYS)
    out = [
        contract_clock(agency, discovered, today, discovered_at),
        _clock("individuals", limit, today, f"{name} tells its {n} clients", "individuals",
               "Without unreasonable delay; this date is the latest."),
    ]
    if n >= SECRETARY_AT:
        out.append(_clock("hhs", limit, today, f"{name} tells HHS (the US health department) with the clients", "hhs",
                          f"{n} is 500 or more.", annual_log=False))
    else:
        log = date(discovered.year, 12, 31) + timedelta(days=60)
        out.append(_clock("hhs", log, today, f"{name} logs it and reports it to HHS (the US health department) with the year", "hhs",
                          f"{n} is under 500.", annual_log=True))
    state, residents = Counter(clients.values()).most_common(1)[0]
    if residents > MEDIA_ABOVE:
        out.append(_clock("media", limit, today, f"{name} tells prominent media in {STATES[state]}", "media",
                          f"{residents} residents of {STATES[state]}, which is more than 500."))
    return out
