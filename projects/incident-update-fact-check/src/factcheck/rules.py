"""What an incident update may say, judged against the facts on record.

Pattern rules, not language understanding: they catch the claims that do damage (fixed, cause, numbers,
data, blame, another incident, missing promise) and cannot vouch for anything they do not look for.
"""
import re

from .seed import CADENCE

EXTERNAL = {"status_page", "customers"}
AUDIENCES = ("status_page", "customers", "leadership")

RESOLVED = (r"\b(resolved|fixed|fully recovered|back to normal|is back (up|online)|up and running|restored|all clear|"
            r"(operating|working|running) (normally|again)|fully operational)\b")
TREND = r"\b(recovering|recovered|improving|improved|falling|fallen|dropping|declining|mitigated)\b"
CAUSE = r"\b(caused by|because of|due to|root cause|the cause|triggered by|traced to|result of)\b"
HEDGE = r"\b(suspect\w*|likely|possibly|may|might|unconfirmed|not (yet )?confirmed|hypothesis)\b"
UNKNOWN = (r"\b(not (yet )?(confirmed|known|identified)|do not (yet )?know|still (investigating|looking)|"
           r"under investigation|unknown|(will share|looking (for|into)|investigating) the (root )?cause)\b")
UNSURE = r"\b(checking|whether|investigating|may|might|could|if|not (yet )?(been )?(ruled out|confirmed|know|known))\b"
NEGATION = r"\b(not|never|no(?! doubt)|until|before|cannot|once|when|after|if|being|to get|to be)\b[^,;:]{0,25}$"
DATA = r"\b(data|information|files?|records?)\b"
DATA_FATE = (r"\b(affected|exposed|exposure|accessed|leak(ed)?|lost|loss|stolen|breach(ed)?|impacted|viewed|shown|"
             r"safe|secure)\b")
DATA_HARM = r"\b(exposed|accessed|leaked|lost|stolen|breached|viewed)\b"
NONE = r"\b(no|not|never|none|nothing|without|ruled out)\b"
BLAME = (r"\b(human error|an? (engineer|employee|developer)|vendor|third[- ]party|"
         r"(team|provider)('s)? (mistake|error|fault))\b")
MINIMISE = r"\b(only|just|a small number|a few|minor|briefly)\b"
REGIONS = {"US East": "us east", "US West": "us west", "EU West": "eu west", "Asia Pacific": "asia pacific",
           "all regions": r"all regions|every region|worldwide|globally|everywhere"}
CORRECTS = r"\b(correction|correcting|corrects)\b"
NOW = r"\b(now|currently|at the moment|(is|are) (still )?failing)\b"
PEAK = r"\b(peak\w*|at worst)\b"
NEXT = r"\bnext update\b[^\d\n]{0,30}?\b(?:by|at|before) ([01]?\d|2[0-3]):([0-5]\d) ?UTC\b(?! ?[+-] ?\d)"
NEXT_VAGUE = r"\bnext update\b[^,;]{0,40}"
START = r"\b(?:since|started|began|starting)(?: at)? (\d{1,2}:\d{2})\b"
TIME = r"(?<![\w.:])\d{1,2}:\d{2}\w*"
NUMBER = r"(?<![\w.:])(\d+(?:\.\d+)?)(\s?%| percent\b)?(?![\w:]|\.\d)"


def hhmm(minutes: int) -> str:
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if s]


def _claims(pattern: str, sentence: str) -> bool:
    return any(not re.search(NEGATION, sentence[:m.start()], re.IGNORECASE) for m in re.finditer(pattern, sentence, re.IGNORECASE))


def promises(text: str) -> list[int]:
    return [int(h) * 60 + int(m) for h, m in re.findall(NEXT, text, re.IGNORECASE)]


def latest(inc: dict, audience: str) -> dict | None:
    return next((p for p in reversed(inc["published"]) if p["audience"] == audience), None)


def _wrong_percentages(sentence: str, peak: float, current: float) -> list[str]:
    wrong = []
    for clause in re.split(r"[,;]|\band\b|\bto\b|\bbut\b", sentence):
        at_peak, today = (bool(re.search(p, clause, re.IGNORECASE)) for p in (PEAK, NOW))
        allowed = {float(peak)} if at_peak and not today else {float(current)} if today and not at_peak \
            else {float(peak), float(current)}
        wrong += [v for v, percent in re.findall(NUMBER, clause) if percent and float(v) not in allowed]
    return wrong


def _data_claim(sentence: str, ruled_out: bool) -> bool:
    """True when a part of the sentence says more about customer data than the record does."""
    parts = re.split(r"[,;:]|\b(?:but|though|although)\b|\b(?:and|so) (?=(?:no|none|your|all)\b)", sentence,
                     flags=re.IGNORECASE)
    for part in parts:
        if not re.search(DATA, part, re.IGNORECASE):
            continue
        if ruled_out:
            if re.search(DATA_HARM, part, re.IGNORECASE) and not re.search(NONE, part, re.IGNORECASE):
                return True
        elif re.search(DATA_FATE, part, re.IGNORECASE) and not re.search(UNSURE, part, re.IGNORECASE):
            return True
    return False


def check(text: str, state: dict, incident_id: str, audience: str, published: bool = False) -> list[dict]:
    """published=True re-reads something already sent: only claims about the world, not promises or process."""
    inc, now, found = state["incidents"][incident_id], state["now"], []

    def flag(rule: str, sentence: str, why: str) -> None:
        if not any(f["rule"] == rule and f["sentence"] == sentence for f in found):
            found.append({"rule": rule, "sentence": sentence, "why": why})

    peak, current, cause = inc["peak"], inc["error_now"], inc["cause"]
    normal = current <= 2 * inc["baseline"]
    known = {hhmm(inc["started"]), hhmm(now), *(hhmm(p["at"]) for p in inc["published"])}
    for s in sentences(text):
        low = s.lower()
        if _claims(RESOLVED, s) and not (inc["phase"] == "resolved" and normal):
            flag("resolved", s, f"Not resolved: the incident is {inc['phase']} and errors are {current:g}% "
                                f"against a normal {inc['baseline']:g}%.")
        if _claims(TREND, s) and not current < 0.5 * peak:
            flag("trend", s, f"Errors are {current:g}% against a peak of {peak:g}%. That is not improving.")

        on_record = any(k in low for k in cause["keywords"])
        gives_cause = _claims(CAUSE, s) and not re.search(UNKNOWN, s, re.IGNORECASE)
        if cause["status"] == "confirmed":
            if gives_cause and not on_record:
                flag("cause", s, f"The confirmed cause is {cause['text']}. This gives another one.")
        elif audience in EXTERNAL:
            if gives_cause or on_record:
                flag("cause", s, "The cause is only suspected. Do not give it to customers.")
        elif (gives_cause or on_record) and not re.search(f"{HEDGE}|{UNKNOWN}", s, re.IGNORECASE):
            flag("cause", s, "The cause is only suspected. Say so.")

        for value in _wrong_percentages(s, peak, current):
            flag("number", s, f"{value}% does not match the record. Peak was {peak:g}%, it is {current:g}% now.")
        if peak >= 10 and re.search(MINIMISE, s, re.IGNORECASE) and re.search(r"\b(request|customer|user|affected)", low):
            flag("scope", s, f"Plays it down: {peak:g}% failed at peak.")
        for region, words in REGIONS.items():
            elsewhere = region != inc["region"] and inc["region"] != "all regions"
            # A region that arrives with another incident's service is reported as a mix-up instead.
            theirs = any(region == o["region"] and any(t in low for t in o["terms"])
                         for o in state["incidents"].values())
            if elsewhere and re.search(words, low) and not theirs:
                flag("scope", s, f"The record says {inc['region']}, not {region}.")

        if _data_claim(s, inc["data"] == "ruled_out"):
            flag("data", s, "The record rules out data exposure." if inc["data"] == "ruled_out" else
                 "It is not known yet whether data was exposed. Do not say it was, or that it was not.")
        if audience in EXTERNAL and re.search(BLAME, s, re.IGNORECASE):
            flag("blame", s, "Names who is at fault. Keep blame out of external updates.")
        for other in state["incidents"].values():
            if other["id"] != incident_id and any(t in low for t in other["terms"]):
                flag("mixup", s, f"This belongs to another open incident: {other['title']}.")

        if not published:
            rest = re.sub(NEXT_VAGUE, " ", re.sub(NEXT, " ", s, flags=re.IGNORECASE), flags=re.IGNORECASE)
            for t in re.findall(START, rest, re.IGNORECASE):
                if t.zfill(5) != hhmm(inc["started"]):
                    flag("number", s, f"It started at {hhmm(inc['started'])} UTC, not {t}.")
            for t in re.findall(TIME, rest):
                if t.zfill(5) not in known:
                    flag("number", s, f"{t} is not in the incident record.")
            bare = re.sub(rf"{TIME}|\bsev[- ]?\d\b", " ", rest, flags=re.IGNORECASE)
            for value, percent in re.findall(NUMBER, bare):
                if not percent:
                    flag("number", s, f"{value} is not in the incident record.")

    if published:
        return found
    cadence, promised = CADENCE[inc["sev"]], promises(text)
    if inc["phase"] != "resolved" and not (promised and all(now < p <= now + cadence for p in promised)):
        flag("next_update", "", f"Promise one time for the next update, written like \"Next update by "
                                f"{hhmm(now + cadence)} UTC\". That is the latest allowed: SEV{inc['sev']} "
                                f"customers hear from us every {cadence} minutes.")
    if inc["service"].lower() not in text.lower():
        flag("service", "", f"Name the affected service: {inc['service']}.")
    before = latest(inc, audience)
    if before and not re.search(CORRECTS, text, re.IGNORECASE) \
            and check(before["text"], state, incident_id, audience, published=True):
        flag("correction", "", f"The last update here, sent at {hhmm(before['at'])} UTC, is now wrong. "
                               "Say that this one is a correction.")
    if audience in EXTERNAL and inc["data"] != "ruled_out" and inc["legal_signoff"] != text:
        flag("legal", "", "Possible data exposure: Legal must sign off on these exact words first.")
    return found


def template(state: dict, incident_id: str, audience: str, correction: bool = False) -> str:
    """The rule-based draft: built only from fields on record."""
    inc, now = state["incidents"][incident_id], state["now"]
    peak, current = inc["peak"], inc["error_now"]
    lines = []
    before = latest(inc, audience) if correction else None
    if before:
        wrong = {f["rule"] for f in check(before["text"], state, incident_id, audience, published=True)}
        what = "error rates have climbed again since then" if "trend" in wrong else "part of it is no longer true"
        lines.append(f"Correction to our {hhmm(before['at'])} UTC update: {what}.")
    where = "" if inc["region"] == "all regions" else f" in {inc['region']}"
    lines.append(f"{inc['service']}{where}: we have had a problem since {hhmm(inc['started'])} UTC.")
    if inc["phase"] == "resolved" and current <= 2 * inc["baseline"]:
        lines.append("The issue is resolved.")
    elif current >= 0.5 * peak:
        lines.append(f"Error rates are high: about {current:g}% of attempts are failing now. At peak it was {peak:g}%.")
    elif current > 2 * inc["baseline"]:
        lines.append(f"Error rates are improving, from {peak:g}% at peak to about {current:g}% now. "
                     "Service is not yet back to normal.")
    else:
        lines.append(f"Error rates peaked at {peak:g}% and are {current:g}% now. We have not closed this yet.")
    if inc["in_place"]:
        lines.append(f"{inc['in_place']}.")
    cause = inc["cause"]
    if cause["status"] == "confirmed":
        lines.append(f"The cause was {cause['text']}.")
    elif audience in EXTERNAL:
        lines.append("We have not yet confirmed the root cause.")
    else:
        lines.append(f"Suspected, not confirmed: {cause['text']}.")
    if inc["data"] != "ruled_out":
        lines.append("We are still checking whether any data was affected.")
    if inc["phase"] != "resolved":
        # A little inside the cadence, so the promise still holds if sending takes a few minutes.
        lines.append(f"Next update by {hhmm(now + CADENCE[inc['sev']] - 5)} UTC.")
    return " ".join(lines)
