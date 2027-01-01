"""The executive summary and the agency letter.

Every draft has the same source of figures: the findings of the count. A model's text (recorded while
building, or from a gateway) is shown only if each figure in it is found there. The check does not
understand the sentences: a right figure beside the wrong word passes, which is why a person signs.
"""

import hashlib
import json
import os
import re
import urllib.request
from functools import lru_cache
from http.client import HTTPException
from pathlib import Path

from . import actor, report
from .data import AGENCIES

RECORDED = Path(__file__).parent / "recorded"
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE = re.compile(rf"\b(?:{MONTHS}) \d{{1,2}}(?:, \d{{4}})?")
TIME = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
NUMBER = re.compile(r"\d+(?:[,.]\d+)*")
WORDS = re.compile(
    r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|"
    r"eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|dozens?)\b", re.IGNORECASE)
# Reassurances that the logs cannot support.
CLAIMS = ("no evidence", "no data", "no other", "not accessed", "no reason to", "has been contained",
          "fully contained", "no further", "not misused", "no misuse")


def _figures(text):
    dates = set(DATE.findall(text))
    # "November 15" is accepted where "November 15, 2026" is a finding.
    dates |= {d.split(",")[0] for d in dates}
    rest = DATE.sub(" ", text)
    times = set(TIME.findall(rest))
    times |= {t[:5] for t in times}
    rest = TIME.sub(" ", rest)
    return dates | times | {n.replace(",", "") for n in NUMBER.findall(rest)} | {w.lower() for w in
                                                                               WORDS.findall(rest)}


def check(text, facts, required):
    """Problems with a model draft; an empty list means it may be shown."""
    allowed = _figures(json.dumps(facts))
    strict = DATE.findall(text)
    loose = _figures(DATE.sub(" ", text)) | set(strict)
    problems = [f"'{f}' is not in the findings" for f in sorted(loose - allowed)]
    problems += [f"'{r}' is missing" for r in required if str(r) not in text.replace(",", "") and str(r) not in text]
    problems += [f"claims '{c}', which the logs cannot show" for c in CLAIMS if c in text.lower()]
    if len(text) > 3000:
        problems.append("longer than one page")
    return problems


def _due(agency, party):
    for c in agency["clocks"]:
        if c["party"] == party:
            return report.day(c["due"])
    return None


def findings(kind, assessment, agency_key):
    """The figures a draft may use. A letter gets its own agency's figures and nobody else's."""
    inv = actor.investigate()
    shared = {
        "verdict": assessment["headline"],
        "day_discovered": report.day(assessment["discovered"]),
        "first_sign_in_utc": inv["start"][11:16],
        "alarm_utc": inv["alarm"]["TimeGenerated"][11:16],
        "what_happened": "An account signed in from a new country without a second factor, gave itself access "
                         "to all agencies' files, listed the storage keys and downloaded client files.",
        "rules": "45 CFR 164.404, 164.406, 164.408, 164.410",
    }

    def one(a):
        rows = {
            "agency": a["name"], "clients_counted": a["clients"], "we_tell_the_agency_by": _due(a, "contract"),
            "clients_must_be_told_by": _due(a, "individuals"), "hhs_by": _due(a, "hhs"),
            "media_by": _due(a, "media"),
        }
        return {k: v for k, v in rows.items() if v is not None}

    if kind == "summary":
        return {**shared, "clients_counted": assessment["total"], "agencies_affected": assessment["agency_count"],
                "agencies": [one(a) for a in assessment["agencies"]]}
    agency = next(a for a in assessment["agencies"] if a["key"] == agency_key)
    own = {k: v for k, v in shared.items() if k != "verdict"}
    return {**own, **one(agency)}


def required(kind, facts):
    keys = ("clients_counted", "day_discovered") if kind == "summary" else (
        "clients_counted", "day_discovered", "clients_must_be_told_by")
    out = [facts[k] for k in keys if facts.get(k)]
    if kind == "summary":
        out += [a["we_tell_the_agency_by"] for a in facts["agencies"]]
    return out


def written_by_rules(kind, facts, assessment):
    if kind == "summary":
        lines = [
            f"{assessment['headline']}.",
            (f"{facts['what_happened']} The first sign-in was at {facts['first_sign_in_utc']} UTC and the alarm "
            f"at {facts['alarm_utc']} UTC. Discovered: {facts['day_discovered']}."),
        ]
        for a in facts["agencies"]:
            line = f"{a['agency']}: {a['clients_counted']} clients counted. We tell the agency by " \
                   f"{a['we_tell_the_agency_by']}."
            if "clients_must_be_told_by" in a:
                line += f" Clients must be told by {a['clients_must_be_told_by']}, HHS by {a['hhs_by']}."
            if "media_by" in a:
                line += f" Prominent media by {a['media_by']}."
            lines.append(line)
        if assessment["total"] != facts["clients_counted"]:
            raise AssertionError("figures differ")
        if assessment["level"] == "low":
            rest = " and who signs the written record of the low probability finding."
        elif assessment["level"] == "none":
            rest = " and who keeps the written record of why this is not a breach."
        else:
            rest = " and the answers to the four risk factors." if assessment["open_factors"] else "."
        lines.append(f"To decide: who signs the agency notices{',' if rest != '.' else ''}{rest} "
                     "This is a work aid, not legal advice.")
        return "\n\n".join(lines)
    lines = [
        f"To: {facts['agency']}",
        (f"We are writing about a security incident we discovered on {facts['day_discovered']}. "
        f"{facts['what_happened']} The first sign-in was at {facts['first_sign_in_utc']} UTC."),
    ]
    if "clients_must_be_told_by" in facts:
        lines.append(f"By our count, files of {facts['clients_counted']} of your clients were reached or cannot be "
                     f"ruled out. Your clients must be told without unreasonable delay and by "
                     f"{facts['clients_must_be_told_by']} at the latest. The date for HHS is {facts['hhs_by']}."
                     + (f" Prominent media must be told by {facts['media_by']}." if "media_by" in facts else ""))
    elif assessment["level"] == "low" and facts["clients_counted"]:
        lines.append(f"Files of {facts['clients_counted']} of your clients were reached or cannot be ruled out. On the "
                     "four risk factors we recorded a low probability that the information was compromised, so we do "
                     "not treat this as a breach. We report the incident to you as our contract requires.")
    else:
        lines.append("On the facts established so far, none of your clients' records count in a breach of unsecured "
                     "health information. We report the incident to you as our contract requires.")
    lines.append("We will send you the list of client numbers and the log rows behind the count.")
    lines.append("Signed: ______")
    return "\n\n".join(lines)


def prompt(kind, facts):
    what = ("a summary of at most 180 words for the executives of the software firm that holds the records, "
            "ending with what they must decide") if kind == "summary" else (
        "a letter of at most 180 words from the software firm to the agency named in the facts, ending with "
        "'Signed: ______'")
    return (
        f"Write {what}.\nUse only the facts below. Every number, date and time must be copied exactly as written "
        "there, with digits, and dates written like 'November 10, 2026'. Do not write numbers as words. Include "
        "the count of clients, the day discovered and every date by which someone must be told. Promise nothing "
        "and give no reassurance the facts do not state: the logs cannot show what was done with the files. Plain "
        "English, US spelling, no headings, no markdown.\n\nFacts:\n" + json.dumps(facts, indent=1)
    )


def _sha(facts):
    return hashlib.sha256(json.dumps(facts, sort_keys=True).encode()).hexdigest()


def recording_name(kind, agency_key):
    return "summary" if kind == "summary" else f"letter-{agency_key}"


def recorded(kind, agency_key, facts):
    path = RECORDED / f"{recording_name(kind, agency_key)}.json"
    if not path.exists():
        return None
    saved = json.loads(path.read_text())
    return saved["text"] if saved["facts_sha256"] == _sha(facts) else None


@lru_cache(maxsize=64)
def _gateway(url, text):
    base = url.rstrip("/")
    if not base.endswith("/chat/completions"):
        base += "/chat/completions" if base.endswith("/v1") else "/v1/chat/completions"
    body = {"model": os.environ.get("LLM_MODEL", "default"), "temperature": 0,
            "messages": [{"role": "user", "content": text}]}
    headers = {"Content-Type": "application/json"}
    if os.environ.get("LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    request = urllib.request.Request(base, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read(100_000))["choices"][0]["message"]["content"].strip()


def draft(kind, assessment, agency_key=None):
    facts = findings(kind, assessment, agency_key)
    url = os.environ.get("LLM_GATEWAY_URL")
    text, source, note = None, None, ""
    if url:
        try:
            text, source = _gateway(url, prompt(kind, facts)), "live"
        except (OSError, HTTPException, ValueError, LookupError, TypeError, AttributeError):  # down or malformed
            note = "No model answer arrived, so the rules wrote this."
    else:
        text, source = recorded(kind, agency_key, facts), "recorded"
        if text is None:
            note = "No recorded model answer fits these figures, so the rules wrote this."
    if text is not None:
        problems = check(text, facts, required(kind, facts))
        if problems:
            note, text = f"A model draft was refused: {problems[0]}.", None
    if text is None:
        text, source = written_by_rules(kind, facts, assessment), "rules"
    title = "Summary for the executives" if kind == "summary" else f"Letter to {AGENCIES[agency_key]['name']}"
    label = {
        "live": "Written by a model. Code found every figure in the findings.",
        "recorded": "Recorded answer of a Claude model. Code found every figure in the findings.",
        "rules": "Written by rules from the count, not by a model.",
    }[source]
    return {"title": title, "text": text, "source": source, "label": f"{label} {note}".strip()}
