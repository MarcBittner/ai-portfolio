"""Reads one work product against the standard. Rules always run; a model may add, and code checks what it adds."""
import re
from http.client import HTTPException

from pydantic import BaseModel

from . import model
from .criteria import CRITERIA

ANY_CASE = re.IGNORECASE
HEADINGS = {
    "gap": r"(?:performance )?gap|problem statement",
    "cause": r"(?:root )?causes?|root cause analysis",
    "sources": r"sources?|references",
    "objectives": r"(?:learning |performance )?objectives?",
    "practice": r"practice(?: activities)?|activities",
    "assessment": r"assessments?(?: items)?|knowledge check",
    "transfer": r"on[- ]the[- ]job measures?|transfer|measures?(?: of success)?",
    "ai": r"ai use|ai used|use of ai",
    "checked": r"(?:human )?checked by|reviewed by|human review",
    "other": r"title|audience|stage|context|modality|duration|notes?|storyboard",
}
HEADING = re.compile(r"^[\s#*>-]*(?:" + "|".join(f"(?P<{k}>{v})" for k, v in HEADINGS.items())
                     + r")\s*\**\s*(?::\**\s*(?P<rest>.*)|$)", ANY_CASE)
ITEM = re.compile(r"^[\s*>-]*(?P<id>(?:LO|[OPAS])\d+)\b\s*(?P<links>\([^)]*\))?\s*[.:)]?\s*\**\s*(?P<text>.*)$", ANY_CASE)
CITED = re.compile(r"\[\s*(S\d+(?:\s*,\s*S\d+)*)\s*\]", ANY_CASE)
VAGUE = re.compile(r"^(?:be able to |to )?(understand|know|learn|appreciate|be aware|be familiar|become|grasp)\b", ANY_CASE)
RECALL_VERB = re.compile(r"^(?:be able to |to )?(list|name|state|define|identify|recall|recognis?z?e|describe|explain|"
                         r"label|outline|summaris?z?e|match)\b", ANY_CASE)
RECALL_ITEM = re.compile(r"multiple[- ]choice|true (?:or|/) false|true/false|quiz|matching|fill in|recall", ANY_CASE)
DOING_ITEM = re.compile(r"\b(?:scenario|simulat|role[- ]?play|observ|demonstrat|cases?\b|on the job|live\b|perform\b|build|draft)", ANY_CASE)
OUTSIDE = re.compile(r"paid on|paid for|bonus|incentive|commission|under-?staffed|short-?staffed|staffing|no time|"
                     r"not enough time|no access|broken|out of date|approval|not allowed|policy", ANY_CASE)
SKILL = re.compile(r"(?:do|does|did) not know|cannot|unsure|never (?:been shown|practi[sc]ed|been trained)|not been shown|"
                   r"lack the skill|not (?:yet )?able|skill gap|knowledge gap", ANY_CASE)
PRIVATE = [("an email address", re.compile(r"[\w.+-]{1,64}@[\w-]+\.[\w.-]*\w")),
           ("an employee number", re.compile(r"\b(?:employee|staff|payroll) (?:no\.?|number|id)[ :#]*[A-Z]*-?\d{3,}", ANY_CASE)),
           ("a phone number", re.compile(r"(?<![\w-])(?:\+\d{1,3}[ -]?)?\(?\d{3}\)?[ -]\d{3}[ -]\d{4}(?!\w)"))]
REACTION = re.compile(r"satisfaction|completion|smile|star rating|enjoy|survey", ANY_CASE)
BEHAVIOUR = re.compile(r"observ|error|rate of|per (?:week|shift|month|call)|audit|incident|calls?\b.*review|spot check", ANY_CASE)
MAX_LINE = 2000  # keeps the patterns fast on a pasted wall of text
# For these the rules count links or patterns, so a model that disagrees is wrong.
COUNTED = {"source", "tested", "practice", "check"}


class Finding(BaseModel):
    criterion: str
    quote: str
    why: str
    by: str = "rule"


class NotChecked(BaseModel):
    criterion: str
    why: str


class Discarded(BaseModel):
    criterion: str
    reason: str


class Result(BaseModel):
    findings: list[Finding]
    not_checked: list[NotChecked]
    discarded: list[Discarded] = []
    source: str = "rules"
    label: str = "Rules only, no model connected"


class Item(BaseModel):
    id: str
    links: list[str]
    text: str
    line: str


def ident(raw: str) -> str:
    return raw.upper().replace("LO", "O")


class Doc:
    def __init__(self, text: str):
        self.text = text
        self.sections: dict[str, str] = {}
        self.items: dict[str, list[Item]] = {}
        self.first_line: dict[str, str] = {}
        current = "other"
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            h = HEADING.match(line)
            if h:
                current = next(k for k in HEADINGS if h.group(k))
                self.sections.setdefault(current, "")
                self.first_line.setdefault(current, line)
                body = h.group("rest") or ""
            else:
                body = line
            self.sections[current] = f"{self.sections.get(current, '')} {body}".strip()
            m = ITEM.match(body)
            if m:
                links = [ident(x) for x in re.findall(r"(?:LO|O)\d+", m.group("links") or "", ANY_CASE)]
                self.items.setdefault(current, []).append(
                    Item(id=ident(m.group("id")), links=links, text=m.group("text"), line=line))

    def linked(self, section: str, objective: str) -> list[Item]:
        return [i for i in self.items.get(section, []) if objective in i.links]


def check(text: str, stage: str) -> Result:
    text = "\n".join(line[:MAX_LINE] for line in text.splitlines())
    d = Doc(text)
    objectives = [i for i in d.items.get("objectives", []) if i.id.startswith("O")]
    found: list[Finding] = []
    skipped: list[NotChecked] = []

    def add(criterion: str, quote: str, why: str) -> None:
        if stage in CRITERIA[criterion].stages:
            found.append(Finding(criterion=criterion, quote=quote, why=why))

    def skip(criterion: str, why: str) -> None:
        if stage in CRITERIA[criterion].stages:
            skipped.append(NotChecked(criterion=criterion, why=why))

    if "gap" not in d.sections:
        skip("gap", "No line that starts with “Performance gap:”.")
    else:
        gap = d.sections["gap"]
        bare = CITED.sub("", gap)
        lacks = [w for w, ok in (("a figure", re.search(r"\d", bare)), ("a source", CITED.search(gap))) if not ok]
        if lacks:
            add("gap", d.first_line["gap"], f"The gap is stated without {' or '.join(lacks)}.")

    if "cause" not in d.sections:
        skip("cause", "No line that starts with “Root cause:”.")
    else:
        cause = d.sections["cause"]
        outside = OUTSIDE.search(cause)
        if outside and not SKILL.search(cause):
            add("cause", d.first_line["cause"],
                f"“{outside.group(0)}” points to how the work is set up. A course will not change that.")
        elif not SKILL.search(cause):
            skip("cause", "The rules cannot tell if this cause is a skill gap. Judge it yourself.")

    listed = {i.id for i in d.items.get("sources", [])}
    for line in text.splitlines():
        for group in CITED.findall(line):
            for sid in re.findall(r"S\d+", group.upper()):
                if sid not in listed:
                    add("source", line.strip(), f"{sid} is cited but it is not in the source list.")

    for line in text.splitlines():
        for what, pattern in PRIVATE:
            if pattern.search(line):
                add("confidential", line.strip(), f"This line contains {what}.")

    if not objectives:
        why = "No numbered objectives (O1, O2) under an “Objectives:” heading."
        for criterion in ("tested", "level", "practice", "verb"):
            skip(criterion, why)
    for section, criterion, missing in (("assessment", "tested", "No assessment item is linked to {}."),
                                        ("practice", "practice", "No practice activity is linked to {}.")):
        items = d.items.get(section, [])
        if objectives and items and not any(i.links for i in items):
            skip(criterion, f"The {section} items name no objective, for example “A1 (O1)”.")
            continue
        for o in objectives:
            if not d.linked(section, o.id):
                add(criterion, o.line, missing.format(o.id))
    for o in objectives:
        vague = VAGUE.match(o.text)
        if vague:
            add("verb", o.line, f"“{vague.group(1)}” cannot be seen or measured.")
            continue
        tests = d.linked("assessment", o.id)
        if tests and not RECALL_VERB.match(o.text) and all(
                RECALL_ITEM.search(t.text) and not DOING_ITEM.search(t.text) for t in tests):
            add("level", tests[0].line, f"{o.id} asks people to do something. This item only shows they remember it.")

    if "transfer" not in d.sections:
        skip("transfer", "No line that starts with “On-the-job measure:”.")
    elif REACTION.search(d.sections["transfer"]) and not BEHAVIOUR.search(d.sections["transfer"]):
        add("transfer", d.first_line["transfer"], "This measures whether people liked or finished it, not what they do.")

    if "ai" not in d.sections and "checked" not in d.sections:
        skip("check", "No “AI use:” or “Checked by:” line.")
    else:
        lacks = [name for key, name in (("ai", "AI use"), ("checked", "Checked by"))
                 if not d.sections.get(key) or re.match(r"(?:pending|tbd|tbc|nobody|none yet)\b", d.sections[key], ANY_CASE)]
        if lacks:
            key = "checked" if "checked" in d.sections else "ai"
            add("check", d.first_line.get(key, ""), f"Not filled in: {' and '.join(lacks)}.")
    return Result(findings=found, not_checked=skipped)


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def judge(raw: object, text: str, stage: str, rules: Result) -> tuple[Finding | None, Discarded | None]:
    """Decides if one model finding may be shown."""
    if not isinstance(raw, dict):
        return None, Discarded(criterion="", reason="Not a finding.")
    criterion, quote, why = (raw.get(k) if isinstance(raw.get(k), str) else "" for k in ("criterion", "quote", "why"))
    if criterion not in CRITERIA or stage not in CRITERIA[criterion].stages:
        return None, Discarded(criterion=criterion[:60], reason="This point is not part of the standard at this stage.")
    quote = squash(quote).strip("\"“”")
    if len(quote) < 10 or quote not in squash(text):
        return None, Discarded(criterion=criterion, reason="The sentence it quotes is not in the document.")
    if criterion in COUNTED and criterion not in {n.criterion for n in rules.not_checked}:
        return None, Discarded(criterion=criterion, reason="The rules counted this and found otherwise.")
    if not why.strip():
        return None, Discarded(criterion=criterion, reason="It gave no reason.")
    return Finding(criterion=criterion, quote=quote[:400], why=why.strip()[:300], by="model"), None


def read(text: str, stage: str, visitor: str = "", chat=None) -> Result:
    result = check(text, stage)
    chat = chat or model.connected()
    if not chat:
        return result
    try:
        answer, label = chat(model.SYSTEM, model.prompt(text, stage), visitor)
        items = model.findings(answer)
    except (OSError, HTTPException, RuntimeError, LookupError, ValueError, TypeError, AttributeError):
        result.label = "Rules only, the model did not answer in a usable form"
        return result
    by_rule = {f.criterion for f in result.findings}
    for raw in items[:12]:
        if isinstance(raw, dict) and isinstance(raw.get("criterion"), str) and raw["criterion"] in by_rule:
            continue
        finding, dropped = judge(raw, text, stage, result)
        if finding:
            result.findings.append(finding)
        elif dropped:
            result.discarded.append(dropped)
    result.source, result.label = "model", str(label)[:80]
    return result
