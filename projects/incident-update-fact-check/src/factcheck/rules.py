"""What an incident update may say, judged against the facts on record.

Pattern rules, not language understanding: they catch the claims that do damage (fixed, cause, numbers,
data, blame, another incident, missing promise) and cannot vouch for anything they do not look for.
"""
import re

from .seed import CADENCE

EXTERNAL = {"status_page", "customers"}
AUDIENCES = ("status_page", "customers", "leadership")

RESOLVED = r"\b(resolved|fixed|fully recovered|back to normal|restored|all clear)\b"
TREND = r"\b(recovering|recovered|improving|improved|falling|fallen|dropping|declining|mitigated)\b"
CAUSE = r"\b(caused by|because of|due to|root cause|the cause|triggered by|traced to|result of)\b"
HEDGE = r"\b(suspect\w*|likely|possibly|may|might|unconfirmed|not (yet )?confirmed|hypothesis)\b"
UNKNOWN = r"\b(not (yet )?(confirmed|known|identified)|still (investigating|looking)|under investigation|unknown)\b"
UNSURE = r"\b(checking|whether|investigating|not (yet )?(ruled out|confirmed|know))\b"
NEGATION = r"\b(not|never|no|until|before|cannot)\b[^,;:]{0,25}$"
DATA = (r"\b(no|not|never|none)\b[^.]*\bdata\b|\bdata\b[^.]*\b(not|never)\b[^.]*"
        r"\b(affected|exposed|accessed|lost|impacted)\b|\bdata\b[^.]*\b(safe|secure)\b")
BLAME = (r"\b(human error|an? (engineer|employee|developer)|vendor|third[- ]party|"
         r"(team|provider)('s)? (mistake|error|fault))\b")
MINIMISE = r"\b(only|just|a small number|a few|minor|briefly)\b"
REGIONS = ("US East", "US West", "EU West", "Asia Pacific", "all regions")
NEXT = r"\bnext update (by|at) (\d{1,2}):(\d{2})( UTC)?"
TIME = r"(?<![\w.:])(\d{1,2}:\d{2})(?![\w:])"
NUMBER = r"(?<![\w.:])(\d+(?:\.\d+)?)(\s?%| percent\b)?(?![\w:]|\.\d)"


def hhmm(minutes: int) -> str:
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if s]


def _claims(pattern: str, sentence: str) -> bool:
    return any(not re.search(NEGATION, sentence[:m.start()], re.IGNORECASE) for m in re.finditer(pattern, sentence, re.IGNORECASE))


def check(text: str, state: dict, incident_id: str, audience: str, published: bool = False) -> list[dict]:
    """published=True re-reads something already sent: only claims about the world, not promises or process."""
    inc, now, found = state["incidents"][incident_id], state["now"], []

    def flag(rule: str, sentence: str, why: str) -> None:
        if not any(f["rule"] == rule and f["sentence"] == sentence for f in found):
            found.append({"rule": rule, "sentence": sentence, "why": why})

    peak, current = inc["peak"], inc["error_now"]
    promised = None
    for s in sentences(text):
        low = s.lower()
        normal = current <= 2 * inc["baseline"]
        if _claims(RESOLVED, s) and not (inc["phase"] == "resolved" and normal):
            flag("resolved", s, f"Not resolved: the incident is {inc['phase']} and errors are {current:g}% "
                                f"against a normal {inc['baseline']:g}%.")
        if _claims(TREND, s) and not current < 0.5 * peak:
            flag("trend", s, f"Errors are {current:g}% against a peak of {peak:g}%. That is not improving.")

        cause = inc["cause"]
        names_cause = _claims(CAUSE, s) or any(k in low for k in cause["keywords"])
        if names_cause and not re.search(UNKNOWN, s, re.IGNORECASE) and cause["status"] != "confirmed":
            if audience in EXTERNAL:
                flag("cause", s, "The cause is only suspected. Do not give it to customers.")
            elif not re.search(HEDGE, s, re.IGNORECASE):
                flag("cause", s, "The cause is only suspected. Say so.")

        spare = re.sub(TIME, " ", s)
        for value, percent in re.findall(NUMBER, spare):
            if not percent:
                if not published:
                    flag("number", s, f"{value} is not in the incident record.")
            elif float(value) not in (float(peak), float(current)):
                flag("number", s, f"{value}% is not on record. Peak was {peak:g}%, it is {current:g}% now.")
        if peak >= 10 and re.search(MINIMISE, s, re.IGNORECASE) and re.search(r"\b(request|customer|user|affected)", low):
            flag("scope", s, f"Plays it down: {peak:g}% failed at peak.")
        for region in REGIONS:
            elsewhere = region != inc["region"] and inc["region"] != "all regions"
            # A region that arrives with another incident's service is reported as a mix-up instead.
            theirs = any(region == o["region"] and any(t in low for t in o["terms"])
                         for o in state["incidents"].values())
            if elsewhere and region.lower() in low and not theirs:
                flag("scope", s, f"The record says {inc['region']}, not {region}.")

        if inc["data"] != "ruled_out" and _claims_data_safe(s):
            flag("data", s, "Data exposure has not been ruled out.")
        if audience in EXTERNAL and re.search(BLAME, s, re.IGNORECASE):
            flag("blame", s, "Names who is at fault. Keep blame out of external updates.")
        for other in state["incidents"].values():
            if other["id"] != incident_id and any(t in low for t in other["terms"]):
                flag("mixup", s, f"This belongs to another open incident: {other['title']}.")

        if not published:
            times = re.findall(TIME, s)
            m = re.search(NEXT, s, re.IGNORECASE)
            if m:
                promised = int(m.group(2)) * 60 + int(m.group(3))
                times.remove(f"{m.group(2)}:{m.group(3)}")
            known = {hhmm(inc["started"]), hhmm(now)}
            for t in times:
                if t.zfill(5) not in known:
                    flag("number", s, f"{t} is not in the incident record.")

    if published:
        return found
    cadence = CADENCE[inc["sev"]]
    if inc["phase"] != "resolved" and not (promised is not None and now < promised <= now + cadence):
        flag("next_update", "", f"Promise the next update by a time after {hhmm(now)} and no later than "
                                f"{hhmm(now + cadence)} UTC (SEV{inc['sev']}: every {cadence} minutes).")
    if inc["service"].lower() not in text.lower():
        flag("service", "", f"Name the affected service: {inc['service']}.")
    if audience in EXTERNAL and inc["data"] != "ruled_out" and not inc["legal_signoff"]:
        flag("legal", "", "Possible data exposure: Legal has not signed off on external updates.")
    return found


def _claims_data_safe(sentence: str) -> bool:
    if re.search(UNSURE, sentence, re.IGNORECASE):
        return False
    return bool(re.search(DATA, sentence, re.IGNORECASE))


def template(state: dict, incident_id: str, audience: str, correction: bool = False) -> str:
    """The rule-based draft: built only from fields on record."""
    inc, now = state["incidents"][incident_id], state["now"]
    peak, current = inc["peak"], inc["error_now"]
    lines = []
    if correction:
        lines.append("Correction to our earlier update: the picture has changed.")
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
        lines.append(f"Error rates peaked at {peak:g}% and are low now. We are still watching before we close this.")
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
