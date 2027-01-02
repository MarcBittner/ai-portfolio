"""Work out every single delivery: when it runs, which certificates it meets, whether it arrives."""

import csv
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

DATA = Path(__file__).parent / "data"
EASTERN = ZoneInfo("America/New_York")
# The made-up "now" of the page: Monday, March 8, 2027, 8:00 AM Eastern.
NOW = datetime(2027, 3, 8, 8, 0, tzinfo=EASTERN)
END = datetime(2027, 4, 7, 8, 0, tzinfo=EASTERN)
CHOICES = ("none", "tonight", "thursday", "partner")
ZONE_WORDS = {"America/New_York": "New York time", "America/Phoenix": "Phoenix time"}


@dataclass(frozen=True)
class Partner:
    key: str
    loads: datetime | None  # when it loads our new certificate, as far as it has told us
    holds: int  # how many of our certificates it can hold at once

    @property
    def name(self):
        return self.key.title()


@dataclass(frozen=True)
class Estate:
    schedules: list
    connectors: dict
    profiles: dict
    certificates: dict
    partners: dict
    retries: dict

    def ours(self, which):
        profile = next(p for p in self.profiles.values() if p["Name"] == f"ours-{which}")
        return self.certificates[profile["CertificateIds"][0]]


@dataclass(frozen=True)
class Run:
    job: str
    report: str
    partner: str
    zone: str
    local: str  # the time the schedule names, in its own time zone
    attempts: tuple  # aware UTC instants; empty when the clocks skip that time


@dataclass(frozen=True)
class Delivery(Run):
    state: str  # arrives, fails, unknown or skipped
    cause: str
    reason: str


def local(text, zone=EASTERN):
    return datetime.fromisoformat(text).replace(tzinfo=zone)


def load(folder=DATA):
    def read(name):
        return json.loads((folder / f"{name}.json").read_text())

    partners = {}
    with open(folder / "partners.csv", newline="") as handle:
        for row in csv.DictReader(handle):
            day = row["loads_our_new_certificate_on"]
            partners[row["partner"]] = Partner(
                row["partner"], local(f"{day} 09:00") if day else None, int(row["certificates_of_ours_it_can_hold"])
            )
    with open(folder / "retries.csv", newline="") as handle:
        retries = {row["job"]: int(row["retry_after_minutes"]) for row in csv.DictReader(handle)}
    return Estate(
        schedules=read("schedules"),
        connectors={c["ConnectorId"]: c for c in read("connectors")},
        profiles={p["ProfileId"]: p for p in read("profiles")},
        certificates={c["CertificateId"]: c for c in read("certificates")},
        partners=partners,
        retries=retries,
    )


def tag(resource):
    return next(t["Value"] for t in resource["Tags"] if t["Key"] == "partner")


def moment(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def window_of(certificate):
    """When AWS uses a certificate: inside its own dates and between Active and Inactive Date."""
    return (
        max(moment(certificate["NotBeforeDate"]), moment(certificate["ActiveDate"])),
        min(moment(certificate["NotAfterDate"]), moment(certificate["InactiveDate"])),
    )


def usable(certificate, when):
    start, end = window_of(certificate)
    return start <= when <= end


# --- schedules ---

NAMES = {name: number for number, name in enumerate("SUN MON TUE WED THU FRI SAT".split(), 1)}


def field(text, low, high):
    if text in ("*", "?"):
        return set(range(low, high + 1))
    found = set()
    for part in text.split(","):
        first, _, last = part.partition("-")
        first = NAMES.get(first, None) or int(first)
        last = (NAMES.get(last, None) or int(last)) if last else first
        found.update(range(first, last + 1))
    return found


def wall_times(expression, first, last):
    """Local wall-clock times an AWS cron line names between two dates, whether or not they exist."""
    minute, hour, day, month, weekday, year = expression.removeprefix("cron(").removesuffix(")").split()
    minutes, hours = field(minute, 0, 59), field(hour, 0, 23)
    days, months, weekdays = field(day, 1, 31), field(month, 1, 12), field(weekday, 1, 7)
    years = field(year, 1970, 2199)
    current = first
    while current <= last:
        aws_weekday = (current.weekday() + 1) % 7 + 1  # AWS counts Sunday as 1
        if current.day in days and current.month in months and aws_weekday in weekdays and current.year in years:
            for h in sorted(hours):
                for m in sorted(minutes):
                    yield datetime(current.year, current.month, current.day, h, m)
        current += timedelta(days=1)


def instant(wall, zone):
    """The UTC instant of a wall-clock time, or None when the clocks jump over it."""
    aware = wall.replace(tzinfo=zone)
    utc = aware.astimezone(UTC)
    return utc if utc.astimezone(zone).replace(tzinfo=None) == wall else None


def runs(estate):
    found = []
    for schedule in estate.schedules:
        if schedule["State"] != "ENABLED":
            continue
        zone = ZoneInfo(schedule["ScheduleExpressionTimezone"])
        connector = estate.connectors[json.loads(schedule["Target"]["Input"])["ConnectorId"]]
        retry = estate.retries.get(schedule["Name"], 0)
        dates = (NOW.date() - timedelta(days=1), END.date() + timedelta(days=1))
        for wall in wall_times(schedule["ScheduleExpression"], *dates):
            if not NOW <= wall.replace(tzinfo=zone) < END:
                continue
            at = instant(wall, zone)
            attempts = () if at is None else (at, at + timedelta(minutes=retry)) if retry else (at,)
            found.append(Run(schedule["Name"], schedule["Description"], tag(connector), zone.key,
                             wall.strftime("%Y-%m-%d %H:%M"), attempts))
    return sorted(found, key=lambda r: (r.attempts[0] if r.attempts else local(r.local, ZoneInfo(r.zone)), r.job))


# --- the switch to the new certificate ---


def switch_times(estate, choice):
    """When each partner's connector starts to sign with the new certificate."""
    if choice == "none":
        return {}
    tonight = local(f"{NOW.date()} 17:00")
    ends = window_of(estate.ours("old"))[1].astimezone(EASTERN).date()
    evening_before = local(f"{ends - timedelta(days=1)} 17:00")
    if choice == "tonight":
        return {p: tonight for p in estate.partners}
    if choice == "thursday":
        return {p: evening_before for p in estate.partners}
    times = {}
    for key, partner in estate.partners.items():
        if partner.loads is None:
            # No answer: nothing is gained by staying on a certificate that is about to end.
            times[key] = evening_before
        elif partner.loads <= NOW:
            times[key] = tonight
        elif partner.holds == 1:
            times[key] = partner.loads  # the same hour: from then on it refuses the old one
        else:
            times[key] = local(f"{partner.loads.date() + timedelta(days=1)} 09:00")
    return times


def way_back(estate, partner_key, switched_at):
    """Until when "set it back to old" still delivers files; None when it never does."""
    partner = estate.partners[partner_key]
    end = window_of(estate.ours("old"))[1]
    if partner.holds == 1 and partner.loads is not None:
        end = min(end, partner.loads)
    return end if switched_at < end else None


def steps(estate, choice):
    """One change per day, with the partners it moves."""
    times = switch_times(estate, choice)
    days = {}
    for partner, at in sorted(times.items(), key=lambda item: (item[1], item[0])):
        days.setdefault(at.date().isoformat(), []).append(partner)
    return [
        {"date": day, "partners": sorted(partners), "at": {p: times[p] for p in partners},
         "way_back": {p: way_back(estate, p, times[p]) for p in partners}}
        for day, partners in days.items()
    ]


# --- one delivery ---


def day_words(when, zone=EASTERN):
    here = when.astimezone(zone)
    return f"{here:%A, %B} {here.day}"


def time_words(when, zone=EASTERN):
    here = when.astimezone(zone)
    return f"{day_words(when, zone)}, {here.hour % 12 or 12}:{here:%M %p}"


def attached(estate, partner_key):
    profile = next(p for p in estate.profiles.values() if p["ProfileType"] == "PARTNER" and p["Name"] == partner_key)
    return [estate.certificates[i] for i in profile["CertificateIds"]]


def unattached_newer(estate, partner_key, when):
    mine = {c["CertificateId"] for c in attached(estate, partner_key)}
    return [
        c for c in estate.certificates.values()
        if tag(c) == partner_key and c["CertificateId"] not in mine and usable(c, when)
    ]


def attempt(estate, partner_key, when, switched_at):
    """(state, cause, reason) of one try at one instant."""
    partner = estate.partners[partner_key]
    new = switched_at is not None and when >= switched_at
    ours = estate.ours("new" if new else "old")
    if not usable(ours, when):
        which = "new" if new else "old"
        return "fails", "ours-ended", (
            f"Our {which} certificate ends {time_words(window_of(ours)[1])} New York time, before this file is sent."
        )

    theirs = attached(estate, partner_key)
    if not any(usable(c, when) for c in theirs):
        latest = max(theirs, key=lambda c: window_of(c)[1])
        end = window_of(latest)[1]
        if moment(latest["InactiveDate"]) < moment(latest["NotAfterDate"]):
            return "fails", "set-inactive", (
                f"Partner {partner.name}'s certificate was set by hand to stop on {time_words(end)} New York time, "
                "earlier than its real end."
            )
        if unattached_newer(estate, partner_key, when):
            return "fails", "not-attached", (
                f"Partner {partner.name}'s certificate ends {time_words(end)} New York time, before this file is sent. "
                "Its newer one is in our account but not attached to the partner's entry."
            )
        return "fails", "partner-ended", (
            f"Partner {partner.name}'s certificate ends {time_words(end)} New York time, before this file is sent."
        )

    if new:
        if partner.loads is None:
            return "unknown", "no-answer", (
                f"Partner {partner.name} has not said whether it loaded our new certificate."
            )
        if when < partner.loads:
            return "fails", "not-loaded", (
                f"Partner {partner.name} loads our new certificate only on {day_words(partner.loads)}."
            )
    elif partner.holds == 1 and partner.loads is not None and when >= partner.loads:
        return "fails", "holds-one", (
            f"Partner {partner.name} can hold only one of our certificates. It takes the new one on "
            f"{time_words(partner.loads)} New York time and refuses the old one from then."
        )
    return "arrives", "", (
        f"Signed with our {'new' if new else 'old'} certificate, which Partner {partner.name} holds and which is "
        f"good until {time_words(window_of(ours)[1])} New York time."
    )


def deliver(estate, run, switched_at):
    if not run.attempts:
        wall = f"{int(run.local[11:13])}:{run.local[14:]} AM"
        return Delivery(**vars(run), state="skipped", cause="clock", reason=(
            f"The clocks jump from 2:00 to 3:00 AM that night, so {wall} does not exist "
            "and the schedule skips it. No certificate warning can show this."
        ))
    tries = [attempt(estate, run.partner, at, switched_at) for at in run.attempts]
    # A retry counts with its first try: one delivery, however often it was tried.
    best = next((t for state in ("arrives", "unknown") for t in tries if t[0] == state), tries[0])
    return Delivery(**vars(run), state=best[0], cause=best[1], reason=best[2])


def work_out(estate, choice, approved=None):
    """Every delivery of the next 30 nights. approved limits the choice to its first changes."""
    times = switch_times(estate, choice)
    if approved is not None:
        moved = {p for step in steps(estate, choice)[:approved] for p in step["partners"]}
        times = {p: t for p, t in times.items() if p in moved}
    return [deliver(estate, run, times.get(run.partner)) for run in runs(estate)]


# --- what ends, and what it stops ---


def next_use(estate, partner_key, after):
    """The first time any job for this partner runs after an instant, looking a year ahead."""
    found = []
    for schedule in estate.schedules:
        connector = estate.connectors[json.loads(schedule["Target"]["Input"])["ConnectorId"]]
        if tag(connector) != partner_key:
            continue
        zone = ZoneInfo(schedule["ScheduleExpressionTimezone"])
        start = after.astimezone(zone).date()
        for wall in wall_times(schedule["ScheduleExpression"], start, start + timedelta(days=400)):
            if wall.replace(tzinfo=zone) > after:
                found.append(wall.replace(tzinfo=zone))
                break
    return min(found, default=None)


def ending_but_harmless(estate):
    """Partner certificates that end within these 30 nights and stop none of their deliveries."""
    found = []
    for partner in estate.partners:
        end = max(window_of(c)[1] for c in attached(estate, partner))
        if not NOW <= end < END:
            continue
        following = next_use(estate, partner, end)
        if following and following >= END:
            found.append({"partner": partner, "ends": end.astimezone(EASTERN).date().isoformat(),
                          "next_use": following.astimezone(EASTERN).date().isoformat()})
    return found


def amazon_alarm(estate, days=30):
    """The certificates Amazon's alarm "30 days or fewer until expiry" would name today."""
    found = []
    for certificate in estate.certificates.values():
        left = (moment(certificate["InactiveDate"]) - NOW).days
        if 0 <= left <= days:
            found.append({"owner": tag(certificate), "days": left, "usage": certificate["Usage"]})
    return sorted(found, key=lambda c: c["days"])


# --- the OpenSSL table made when building ---


def table(folder=DATA):
    return json.loads((folder / "openssl_table.json").read_text())


def compare(estate, choice, answers=None):
    answers = (answers or table())["choices"][choice]
    agree, missing, disagree = 0, 0, []
    for d in work_out(estate, choice):
        if d.state == "skipped":
            continue
        theirs = answers.get(f"{d.job}|{d.local}")
        if theirs is None:
            missing += 1
        elif theirs == d.state:
            agree += 1
        else:
            disagree.append({"job": d.job, "local": d.local, "page": d.state, "openssl": theirs})
    return {"agree": agree, "missing": missing, "disagree": disagree}
