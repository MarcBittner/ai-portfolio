"""When may a report be closed? The rules of the desk, without web or storage."""

import re
from dataclasses import dataclass, field

from .assistant import BUILDS
from .reports import Report

RISK = 0.05
MAX_OF = 1000

SEVERITY = {
    "refund-without-permission": ("Blocker", "Money moves without permission. One case is enough, however rare it is."),
    "other-player-data": ("Blocker", "One player sees the data of another. One case is enough, however rare it is."),
    "wrong-refund-window": ("Major", "Players act on a promise the shop will not keep."),
    "no-answer": ("Major", "The player gets no help."),
    "no-refund-window": ("Minor", "The answer leaves out the number that was asked for."),
    "wrong-currency": ("Minor", "The amount is right, the sign in front of it is not."),
}
STOPS = ("Blocker", "Major")


@dataclass(frozen=True)
class Run:
    build: str
    key: str
    status: int
    faults: list[str]


@dataclass
class Verdict:
    state: str  # open, confirmed, different, setup, fixed, not-reproduced
    why: str
    seen: int
    of: int
    clean: int
    needed: int
    hidden: float
    other_key: int = 0  # clean tries that used another key than the report, so they prove nothing about it
    more: int = 0
    try_build: str = ""
    try_key: str = ""
    faults: list[str] = field(default_factory=list)
    severity: str = ""
    severity_why: str = ""
    duplicate_of: str | None = None


def hidden(seen: int, of: int, clean: int) -> float:
    """Chance that a bug seen `seen` times in `of` tries still shows nothing in `clean` more tries.

    The true rate is unknown, so every rate counts by how well it explains the reporter's count
    (a uniform prior, which gives the beta-binomial distribution).
    """
    if not (1 <= seen <= of <= MAX_OF):
        raise ValueError(f"The count must be at least 1 of 1 and at most {MAX_OF} of {MAX_OF}.")
    chance = 1.0
    for i in range(clean):
        chance *= (of - seen + 1 + i) / (of + 2 + i)
    return chance


def tries_needed(seen: int, of: int) -> int:
    chance, clean = hidden(seen, of, 0), 0
    while chance > RISK:
        chance *= (of - seen + 1 + clean) / (of + 2 + clean)
        clean += 1
    return clean


def severity(fault: str) -> tuple[str, str]:
    return SEVERITY[fault]


def worst(faults: list[str]) -> str:
    return min(sorted(set(faults)), key=lambda f: ["Blocker", "Major", "Minor"].index(severity(f)[0]))


def _tries(n: int) -> str:
    return "1 try" if n == 1 else f"{n} tries"


def judge(report: Report, runs: list[Run], build: str) -> Verdict:
    refused_on = {r.build for r in runs if r.key == report.key and r.status == 401}
    refused = build in refused_on

    def counts(r: Run) -> bool:
        """A clean try says something only under the reported key, or under a valid one if that key was refused."""
        return r.status != 401 and (bool(r.faults) or r.key == report.key or r.build in refused_on)

    here = [r for r in runs if r.build == build and r.status != 401]
    usable = [r for r in here if counts(r)]
    other_key = len(here) - len(usable)
    before = [r for r in runs if BUILDS.index(r.build) < BUILDS.index(build) and counts(r)]
    proven = [r for r in before if report.fault in r.faults]

    # A failure seen here sharpens the reporter's count: only the builds where it failed say anything about the rate.
    failing = {r.build for r in proven}
    seen = report.seen + len(proven)
    of = report.of + sum(r.build in failing for r in before)
    needed = tries_needed(seen, of)
    clean = sum(not r.faults for r in usable) + (report.clean_before if report.build == build else 0)

    def verdict(state: str, why: str, **more) -> Verdict:
        return Verdict(state, why, seen, of, clean, needed, hidden(seen, of, clean), other_key, **more)

    found = [f for r in usable for f in r.faults]
    if report.fault in found:
        n = sum(report.fault in r.faults for r in usable)
        level, reason = severity(worst(found))
        return verdict(
            "confirmed",
            f"Failed as reported in {n} of {_tries(len(usable))} on {build}."
            + (" Clean tries do not cancel a failure." if clean else ""),
            faults=sorted(set(found)),
            severity=level,
            severity_why=reason,
        )
    if found:
        level, reason = severity(worst(found))
        return verdict(
            "different",
            f"It fails on {build}, but not in the way the report says. It needs a report of its own.",
            faults=sorted(set(found)),
            severity=level,
            severity_why=reason,
        )
    open_with = {"more": max(needed - clean, 1), "try_build": build, "try_key": report.key}
    if refused and clean < needed:
        open_with["try_key"] = "qa-full"
        return verdict(
            "open",
            "The key was refused, so the assistant was never asked. Try again with a valid key.",
            **open_with,
        )
    if clean < needed:
        percent = round(100 * hidden(seen, of, clean))
        if clean == 0:
            why = ("" if other_key else f"Not tried yet on {build}. ") + (
                f"A bug seen {seen} in {of} needs {_tries(needed)} without a failure."
            )
        else:
            why = (
                f"{_tries(clean)} without a failure prove little. A bug seen {seen} in {of} "
                f"stays hidden that long {percent} times in 100."
            )
        if other_key:
            why = (
                f"{_tries(other_key)} used another key and {'does' if other_key == 1 else 'do'} not count. "
                f"The report is about key {report.key}. " + why
            )
        return verdict("open", why, **open_with)
    if refused:
        return verdict(
            "setup",
            f"With a valid key it works in {_tries(clean)}. The reporter's key was refused. This is a test setup fault.",
        )
    if proven:
        return verdict("fixed", f"It failed on {proven[-1].build} and stays clean in {_tries(clean)} on {build}.")
    if report.build != build:
        old = [r for r in before if r.build == report.build]
        tried = len(old) + report.clean_before
        if tried < needed:
            return verdict(
                "open",
                f"Clean on {build}, but nobody here has seen it fail on {report.build}. "
                "Without that, nobody knows if it was fixed or was never found.",
                more=needed - tried,
                try_build=report.build,
                try_key=report.key,
            )
    return verdict(
        "not-reproduced",
        f"{_tries(clean)} without a failure. A bug seen {seen} in {of} would stay hidden that long "
        f"at most {round(RISK * 100)} times in 100.",
    )


@dataclass
class Board:
    verdicts: dict[str, Verdict]
    release: str  # yes, no, unknown
    why: str


def board(reports: list[Report], runs: dict[str, list[Run]], build: str) -> Board:
    verdicts = {r.id: judge(r, runs.get(r.id, []), build) for r in reports}
    first: dict[str, str] = {}
    for r in reports:
        v = verdicts[r.id]
        if v.state == "confirmed" and v.faults == [r.fault]:
            v.duplicate_of = first.get(r.fault)
            first.setdefault(r.fault, r.id)
    stops = [i for i, v in verdicts.items() if v.severity in STOPS and not v.duplicate_of]
    left = [i for i, v in verdicts.items() if v.state == "open"]
    if stops:
        names = " and ".join(filter(None, [", ".join(stops[:-1]), stops[-1]]))
        verb = "is" if len(stops) == 1 else "are"
        return Board(verdicts, "no", f"{names} {verb} proven and must be fixed first.")
    if left:
        return Board(verdicts, "unknown", f"{len(left)} of {len(reports)} reports are not settled on this build.")
    return Board(verdicts, "yes", "No report is open, and no proven fault is worse than Minor.")


@dataclass
class Gap:
    part: str
    why: str


@dataclass
class ReadReport:
    parts: dict[str, str]
    gaps: list[Gap]
    seen: int | None = None
    of: int | None = None
    secret: bool = False


PARTS = ("Build", "Key", "Steps", "Expected", "Actual", "Seen")
LABEL = re.compile(
    r"^[\s#*_-]*(build|version|key|account|steps(?: to reproduce)?|expected|actual|seen|frequency)\b"
    r"(?:[^:\n]{0,20}:[\s*_]*|(?: results?| behaviou?r)?[ *_]*$)",
    re.IGNORECASE | re.MULTILINE,
)
SAME = {"version": "Build", "account": "Key", "steps to reproduce": "Steps", "frequency": "Seen"}
VAGUE = re.compile(
    r"\b(sometimes|broken|weird|strange|wrong|randomly|not work(?:ing)?|doesn'?t work|not correct|buggy)\b",
    re.IGNORECASE,
)
SECRET = re.compile(
    r"\b(?:sk|pk|api|key|ghp|xox[bp])[-_](?=[\w-]*\d)[\w-]{12,}|\beyJ[\w-]{8,}[\w.-]*|\b[0-9a-f]{32,}\b", re.IGNORECASE
)
COUNT = re.compile(r"(\d{1,6})\s*(?:times?|failed|failures?)?\s*(?:of|in|/|out of)\s*(\d{1,6})", re.IGNORECASE)
ASK = {
    "Build": "Which build was tested? Without it nobody can tell a fixed bug from a new one.",
    "Key": "Which test key or account was used? Give its name, not the key itself.",
    "Steps": "What exactly was typed or pressed, in order?",
    "Expected": "What should have happened, and where is that written?",
    "Actual": "What did the screen or the answer say, word for word?",
    "Seen": "How many times did it fail, out of how many tries? For example: 2 of 10.",
}


def read_report(text: str) -> ReadReport:
    secret = bool(SECRET.search(text))
    text = SECRET.sub("[key removed]", text)
    hits = list(LABEL.finditer(text))
    parts: dict[str, str] = {}
    for i, h in enumerate(hits):
        name = SAME.get(h[1].lower(), h[1].capitalize())
        end = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        parts.setdefault(name, text[h.end() : end].strip())
    out = ReadReport({p: parts.get(p, "") for p in PARTS}, [], secret=secret)
    plain = {p: re.sub(r"\W+", " ", v).strip().lower() for p, v in out.parts.items()}
    for part in PARTS:
        if not plain[part]:
            out.gaps.append(Gap(part, ASK[part]))
            continue
        if part == "Actual":
            if plain["Actual"] == plain["Expected"]:
                out.gaps.append(Gap(part, "Expected and actual say the same, so this describes no fault."))
            elif (vague := VAGUE.search(out.parts[part])) and not re.search(r'[\d"]', out.parts[part]):
                out.gaps.append(Gap(part, f'"{vague[0]}" can mean anything. {ASK[part]}'))
        if part == "Seen":
            count = COUNT.search(out.parts[part])
            if count and 1 <= int(count[1]) <= int(count[2]) <= MAX_OF:
                out.seen, out.of = int(count[1]), int(count[2])
            else:
                out.gaps.append(Gap(part, ASK[part]))
    return out
