"""Who must know what, and when. Every company, report, date and rule here is made up.

Time is counted in hours: 0 is midnight at the start of Day 1. The plan is a pure function of the
report and the one change, so nothing a visitor does is stored.
"""

import re

REPORTS = {
    "only-us": {
        "title": "It affects only our app",
        "detail": "A researcher writes: our app has a flaw where it imports an address book, a list of saved contacts.",
    },
    "shared": {
        "title": "It sits in a library others use",
        "detail": "The flaw in our address book import is in a library, shared code that two other projects also use.",
    },
    "public": {
        "title": "It is already public",
        "detail": "Our address book import has a flaw, and someone posted about it online two hours ago.",
    },
}

CHANGES = {
    "none": "As planned",
    "slip": "The repair slips five days",
    "early": "Someone publishes early",
    "used": "We see it being used",
}

AUDIENCES = {
    "researcher": "the researcher",
    "fixteam": "the fix team",
    "others": "the two other projects",
    "support": "our support staff",
    "public": "the public",
}

HOUSE_RULES = [
    "Confirm to the researcher within 24 hours that the report arrived.",
    "Confirm or dismiss the flaw within 2 days.",
    "Tell other affected projects the day the flaw is confirmed.",
    "Release normally 6 days after confirming, or 3 days once it is public or being used.",
    "Wait 7 days after the repair before the public notice, so people can update first.",
    "If it becomes public or is used, publish what is confirmed within 4 hours.",
]

# Words that tell a reader something. A message may only use them once its audience may know it.
WORDS = {
    "flaw": (r"\b(flaws?|vulnerab\w*|security|exploit\w*)\b", "that there is a flaw"),
    "part": (r"address book", "which part of the app it is in"),
    "library": (r"\b(library|other projects?)\b", "that other projects have the same flaw"),
    "use": (r"\b(being used|seen it used|is used|attack\w*)\b", "that it has been used"),
}
CIRCLE = {"researcher", "fixteam", "others"}


def at(day, hour):
    return (day - 1) * 24 + hour


def when(t):
    return f"Day {t // 24 + 1}, {t % 24:02d}:00"


def blocked(report, change):
    if report == "public" and change == "early":
        return "It is already public, so nobody can publish it early."
    return ""


class Timeline:
    def __init__(self, report, change):
        public, shared = report == "public", report == "shared"
        self.report, self.change, self.shared = report, change, shared
        self.confirmed = at(2, 11)
        self.planned_repair = at(5, 10) if public else at(8, 10)
        self.event = at(4, 14)
        self.repair = self.planned_repair + (5 * 24 if change == "slip" else 0)
        if change in ("early", "used"):
            self.repair = min(self.planned_repair, at(5, 10))
        self.slip_known = self.planned_repair - 2 * 24
        # When a new release day goes on record.
        self.date_known = self.slip_known if change == "slip" else self.event
        self.published = at(1, 7) if public else self.event if change == "early" else None
        self.used = self.event if change == "used" else None
        opened = [t for t in (self.published, self.used) if t is not None]
        self.open_from = min(opened) if opened else None
        # The last public notice: with the repair once it is public, else after the quiet week.
        self.final = self.repair if self.open_from is not None else self.repair + 7 * 24

    def notice_times(self):
        times = []
        if self.report == "public":
            times += [("first-word", at(1, 15)), ("confirmed-notice", self.confirmed + 3)]
            if self.change == "slip":
                times.append(("delay-notice", self.planned_repair))
        if self.change in ("early", "used"):
            times.append(("news-notice", self.event + 4))
        times.append(("final-notice", self.final))
        return sorted(times, key=lambda item: item[1])

    def may_know(self, audience, t):
        if audience in CIRCLE:
            return set(WORDS)
        public_knows = (self.open_from is not None and t >= self.open_from) or t >= self.final
        if not public_knows:
            return set()
        allowed = {"flaw", "part"}
        if self.used is not None and t >= self.used or t >= self.final:
            allowed.add("use")
        if self.shared:
            # Until the others have repaired, naming our part would show their users where to look.
            allowed = allowed - {"part"} if t < self.repair else allowed | {"library"}
        return allowed

    def leaks(self, audience, t, text):
        allowed = self.may_know(audience, t)
        return [
            f"Gives away {label} to {AUDIENCES[audience]}."
            for atom, (pattern, label) in WORDS.items()
            if atom not in allowed and re.search(pattern, text, re.IGNORECASE)
        ]

    def facts(self, t):
        """Fact name to (what is on record, since when). A name that is absent has no fact at all."""
        facts = {
            "received": ("A researcher's report is on file.", at(1, 9)),
            "confirmed": ("The fix team reproduced the flaw.", self.confirmed),
            "part": ("The flaw is in the address book import.", self.confirmed),
            "workaround": ("The fix team checked: leaving the import unused avoids it.", self.confirmed),
            "released": ("Version 4.2 is released.", self.repair),
            "plan": (
                f"The repair is planned for {when(self.repair)}.",
                self.date_known if self.repair != self.planned_repair else self.confirmed + 1,
            ),
            "thanks": ("The researcher agreed to be thanked.", at(2, 16)),
        }
        if self.repair != self.planned_repair and t < self.date_known:
            facts["plan"] = (f"The repair is planned for {when(self.planned_repair)}.", self.confirmed + 1)
        if self.published is not None:
            facts["published"] = ("Someone else published the flaw.", self.published)
        if self.used is not None:
            facts["used"] = ("The security lead has seen it used.", self.used)
        if self.used is None or t < self.used:
            facts["not_seen"] = (f"Our checks up to {when(t)} found no use of it.", max(t, self.confirmed))
        if self.shared:
            facts["others_repaired"] = ("Both other projects released their repairs.", self.repair)
        return facts

    def notice(self, t):
        facts = self.facts(t)
        planned = facts["plan"][0].removeprefix("The repair is planned for ").rstrip(".")
        before = t < self.repair
        # (wanted in this notice, sentence, fact it needs)
        pool = [
            (self.published is not None, "Someone has published a report about a flaw in our app.", "published"),
            (t < self.confirmed, "We are checking the report.", "received"),
            (True, "We have confirmed a flaw in our app.", "confirmed"),
            (True, "It is in the address book import.", "part"),
            (self.shared, "It came from a software library that two other projects also use.", "others_repaired"),
            (self.used is not None, "We have seen this flaw being used.", "used"),
            (self.used is None, f"As of {when(t)} we have seen no sign that anyone used it.", "not_seen"),
            (True, "Update to version 4.2. It repairs the flaw.", "released"),
            (before, f"A repair is not ready yet. We plan to release it on {planned}.", "plan"),
            (before, "Until you update, do not use the address book import.", "workaround"),
            (not before, "We thank the researcher who reported it.", "thanks"),
            (True, "No user was affected.", None),
        ]
        sentences, refused = [], []
        for wanted, text, name in pool:
            if not wanted:
                continue
            if name not in facts:
                refused.append({"text": text, "why": "No fact on record says this."})
                continue
            fact, since = facts[name]
            if since > t:
                refused.append({"text": text, "why": f"This is only on record from {when(since)}."})
            elif self.leaks("public", t, text):
                why = " ".join(self.leaks("public", t, text))
                refused.append({"text": text, "why": why})
            else:
                sentences.append({"text": text, "fact": fact, "fact_at": since, "fact_when": when(since)})
        return {"at": t, "when": when(t), "sentences": sentences, "refused": refused}


def rows_for(line):
    rows = []

    def add(key, t, who, does, audience=None, says=""):
        rows.append({"key": key, "at": t, "when": when(t), "who": who, "does": does, "audience": audience, "says": says})

    public, shared, change = line.report == "public", line.shared, line.change
    repair = when(line.planned_repair)
    if public:
        add("already-public", at(1, 7), "Someone outside", "Posts about the flaw online.")
    add("arrives", at(1, 9), "Security lead", "Gets the report at the contact in our security.txt file.")
    add("receipt", at(1, 13), "Security lead", "Confirms the report arrived.", "researcher",
        "We have your report about a flaw in the address book import. We will write again tomorrow.")
    add("confirm", line.confirmed, "Fix team", "Reproduces and confirms the flaw.", "fixteam",
        "Confirmed: a flaw in the address book import. The full report stays with this team.")
    add("start", line.confirmed + 1, "Fix team", f"Starts the repair, to release on {repair}.")
    if shared:
        add("warn-others", at(2, 15), "Partner contact", "Warns the other projects privately.", "others",
            f"The library we both use has a flaw. Keep it to your repair team. Shared release day: {repair}.")
    add("dates", at(2, 16), "Security lead", "Gives the dates and asks about thanks.", "researcher",
        f"We confirmed the flaw. Planned release: {repair}. May we thank you by name?")
    if change in ("early", "used"):
        event = "Learns that someone published the flaw." if change == "early" else "Learns the flaw is being used."
        moved = line.repair != line.planned_repair
        new = when(line.repair)
        add("event", line.event, "Security lead", event, "fixteam" if moved else None,
            f"The release moves up from {repair} to {new}." if moved else "")
        if moved:
            add("new-dates", line.event + 1, "Security lead", "Sends the new date.", "researcher",
                f"The release now comes earlier: {new}.")
        if shared:
            news = "It is now public" if change == "early" else "It is now being used"
            add("alert-others", line.event, "Partner contact", "Calls the other projects first.", "others",
                f"{news}. Please repair now. New shared release day: {new}. We publish what is confirmed in 4 hours, without naming the library.")
    if change == "slip":
        new = when(line.repair)
        add("slip", line.slip_known, "Release manager", f"Reports the repair is late: now {new}.", "fixteam",
            f"The release moves from {repair} to {new}.")
        add("new-dates", line.slip_known + 1, "Security lead", "Sends the new date.", "researcher",
            f"Our repair is late. The new release day is {new}.")
        if shared:
            add("hold", line.slip_known + 1, "Partner contact", "Asks the other projects to hold their release.",
                "others", f"Please hold until {new}. Your published repair could show what is wrong in ours.")
    known = line.open_from is not None
    note = "Version 4.2 repairs the flaw in the address book import." if known else (
        "Version 4.2: stability and maintenance update.")
    together = "Releases version 4.2, on the same day as both other projects." if shared else "Releases version 4.2."
    add("release", line.repair, "Release manager", together, "public", note)
    add("support", line.repair, "Support lead", "Briefs support.", "support",
        "Version 4.2 repairs the flaw. Ask people to install it." if known
        else "Version 4.2 is out. Ask people to install it. Pass hard questions to Communications.")
    labels = {
        "first-word": "Publishes a first short notice.",
        "confirmed-notice": "Publishes what is now confirmed.",
        "delay-notice": "Says the repair is late.",
        "news-notice": "Publishes what people can do now.",
        "final-notice": "Publishes the full public notice.",
    }
    for key, t in line.notice_times():
        text = " ".join(s["text"] for s in line.notice(t)["sentences"])
        add(key, t, "Communications", labels[key], "public", text)
    rows.sort(key=lambda r: r["at"])
    return rows


def statements_for(line):
    """What to answer anyone outside who asks, for every hour from the report on."""
    first = "We do not discuss reports while we look into them. You can send one to the contact on our website."
    if line.report == "public":
        first = "We have seen the post and are looking into it. We will write today."
    starts = [(at(1, 9), first)]
    if line.change in ("early", "used") and line.report != "public":
        starts.append((line.event, "We are looking into it and will write today."))
    notices = line.notice_times()
    if line.open_from is None:
        starts.append((line.repair, "Version 4.2 is out. Please install it."))
    for _, t in notices:
        starts.append((t, f"Give the notice of {when(t)}, and add nothing to it."))
    starts.sort(key=lambda s: s[0])
    return [
        {
            "from": t,
            "until": starts[i + 1][0] if i + 1 < len(starts) else None,
            "from_when": when(t),
            "until_when": when(starts[i + 1][0]) if i + 1 < len(starts) else "onwards",
            "say": say,
        }
        for i, (t, say) in enumerate(starts)
    ]


REASONS = {
    "slip": {
        "slip": "Your change. The team finds out two days before the planned day.",
        "new-dates": "The researcher is kept up to date when a date moves.",
        "hold": "Publishing their repair can disclose the same flaw in ours, so the release stays shared.",
        "release": "Your change: five days later.",
        "support": "Support is told when the repair is out.",
        "delay-notice": "The public already knows, so it is told the repair is late.",
        "final-notice": "The last notice is timed from the repair, so it moves with it.",
    },
    "early": {
        "event": "Your change. The agreement to stay quiet is over.",
        "new-dates": "The researcher is kept up to date when a date moves.",
        "alert-others": "Affected projects hear before the public does.",
        "news-notice": "It is public, so people are told what is confirmed before the repair is ready.",
        "release": "It is public, so the repair comes 3 days after confirming, and the note says what it repairs.",
        "support": "The public knows, so support may say what the update repairs.",
        "final-notice": "The quiet week protected an unknown flaw. It is known now, so nothing is left to wait for.",
    },
}
REASONS["used"] = REASONS["early"] | {
    "event": "Your change. People are at risk now, so the quiet plan ends.",
    "news-notice": "It is being used, so people are told what is confirmed before the repair is ready.",
    "release": "It is being used, so the repair comes 3 days after confirming, and the note says what it repairs.",
}


def changes_between(before, after, change):
    old = {r["key"]: r for r in before}
    new = {r["key"]: r for r in after}
    out = []
    for key in [r["key"] for r in after] + [r["key"] for r in before if r["key"] not in new]:
        was, now = old.get(key), new.get(key)
        if was is None:
            kind, what = "added", f"{now['when']}: {now['does']}"
        elif now is None:
            kind, what = "removed", f"{was['when']}: {was['does']}"
        elif was["at"] != now["at"]:
            kind, what = "moved", f"{now['does']} {was['when']} becomes {now['when']}."
        elif was["says"] != now["says"] or was["does"] != now["does"]:
            kind, what = "reworded", f"{now['when']}: {now['does']}"
        else:
            continue
        # Rows without their own reason only differ because a date inside their words moved.
        why = REASONS[change].get(key, "The date written in this message follows the new plan.")
        if key == "final-notice" and kind == "reworded":
            why = "The notice now says the flaw has been used, because that is now on record."
        out.append({"key": key, "kind": kind, "what": what, "why": why})
    return out


def build(report, change="none"):
    if report not in REPORTS or change not in CHANGES or blocked(report, change):
        raise ValueError(blocked(report, change) or "unknown report or change")
    line = Timeline(report, change)
    rows = rows_for(line)
    messages = []
    for r in rows:
        r["to"] = AUDIENCES.get(r["audience"], "")
        r["leaks"] = line.leaks(r["audience"], r["at"], r["says"]) if r["says"] else []
        if r["says"]:
            messages.append({"audience": r["audience"], "at": r["at"], "holding": False, "leaks": r["leaks"]})
    statements = statements_for(line)
    for s in statements:
        s["leaks"] = line.leaks("public", s["from"], s["say"])
        messages.append({"audience": "public", "at": s["from"], "holding": True, "leaks": s["leaks"]})
    part = "shared library" if line.shared else "address book import"
    tempting = f"Version 4.2 repairs a flaw in the {part}."
    base = rows if change == "none" else rows_for(Timeline(report, "none"))
    return {
        "report": REPORTS[report],
        "change": CHANGES[change],
        "rows": rows,
        "messages": messages,
        "statements": statements,
        "notices": [line.notice(t) for _, t in line.notice_times()],
        "tempting": {"when": when(line.repair), "text": tempting, "leaks": line.leaks("public", line.repair, tempting)},
        "changes": [] if change == "none" else changes_between(base, rows, change),
        "repair_at": line.repair,
        "open_from": line.open_from,
    }
