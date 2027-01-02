"""May this file go? The pattern part comes from the rule package; the rest is a lookup in the firm's own lists."""

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import extract, sit

DATA = Path(__file__).parent / "data"
FIRM = json.loads((DATA / "firm.json").read_text(encoding="utf-8"))
RULES = sit.load()
NEAR = "Lanternfield process word near a number"
NAMED = "Lanternfield process value"
TAGS = "Lanternfield secret plant tag"
SETTINGS = {
    "label": "Only what somebody has labeled Confidential",
    "near": "Also every process word with a number near it",
    "named": "Also a process word and a number with its unit near our own material or plant names, "
             "or near “we” or “our”, but not values we have published",
}
PROCESS_OF = (("Firing", r"fir|calcin|sinter|hold|held|dwell|ramp|oxygen|hot zone|soak|peak|heat-up|muffle"), ("Milling", r"mill|grind|rotor|tip speed|beads"),
              ("Coating", r"coat|dried|dry at|dryer|drum|slot die|pump"), ("Mixing", r"precursor|slurry|mix|ratio|lithium|feed|blend|dosing|wash|stir|recipe"))
PROCESS_OF_PROJECT = {"kiln upgrade": "Firing", "coating trial": "Coating", "powder analysis": "Mixing",
                      "cell testing": "Milling"}
COUNT = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
VALUE_WITH_UNIT = RULES[0]["Regex_value_with_unit"]


@dataclass
class Passage:
    text: str
    where: str
    reason: str
    process: str
    block: int


@dataclass
class Result:
    verdict: str  # "go", "stop" or "person"
    passages: list = field(default_factory=list)
    unread: list = field(default_factory=list)
    label: str | None = None
    missed_by_plain_rule: int = 0
    inside: bool = False
    receiver_problems: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    approver: dict | None = None
    open_account: str | None = None


def canonical(value):
    """A value with its unit as (number, unit) tuples, so 1364 °F equals 740 °C."""
    numbers = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", value)]
    unit = re.sub(r"^[\d.\s±–-]+(?:to\s*[\d.]+\s*)?", "", value).strip()
    if "±" in value:
        return [(None, unit)]
    temperature = re.fullmatch(r"(?:°|deg|degrees?)?\s?(C|F|K|Celsius|Fahrenheit)", unit)
    out = []
    for n in numbers:
        if temperature:
            scale = temperature.group(1)[0]
            n = (n - 32) / 1.8 if scale == "F" else n - 273.15 if scale == "K" else n
            out.append((round(n), "°C"))
        elif re.fullmatch(r"h|hrs?|[Hh]ours?", unit):
            out.append((n, "h"))
        else:
            out.append((n, unit))
    return out


PUBLISHED = {pair for v in FIRM["published"]["values"] for pair in canonical(v)}


def sentence_around(text, at):
    start = 0
    for end in [m.end() for m in re.finditer(r"[.!?](?=\s)|\n", text)] + [len(text)]:
        if at < end:
            return text[start:end]
        start = end
    return text[start:]


def published_only(sentence):
    """True when every value in the sentence is one we have published for the published process."""
    values = [pair for m in VALUE_WITH_UNIT.finditer(sentence) for pair in canonical(m.group())]
    return bool(values) and all(v in PUBLISHED for v in values) and bool(re.search(PROCESS_OF[0][1], sentence, re.IGNORECASE))


def process_of(words):
    for name, pattern in PROCESS_OF:
        if re.search(pattern, words, re.IGNORECASE):
            return name
    return None


def reason_for(match, text):
    sentence = sentence_around(text, match["start"])
    word = match["support"].get("Keyword_process") or match["support"].get("Keyword_process_wide")
    name = match["support"].get("Keyword_own_name")
    if not word:
        tag = match["value"]
        return f"{tag} is a secret sensor: {FIRM['secret_tags'][tag.upper()]}", "Pilot plant data"
    together = all(re.search(rf"\b{re.escape(s.group())}\b", sentence, re.IGNORECASE) for s in (word, name) if s)
    where = "in one sentence with" if together else "within 300 characters of"
    said = f"“{word.group()}”"
    if name:
        ours = name.group().lower() in ("we", "our")
        said += f" and “{name.group()}”, so it is about us" if ours else f" and our own name “{name.group()}”"
    return f"{match['value']} {where} {said}", process_of(word.group()) or "Firing"


def matches_for(text, setting):
    if setting == "near":
        return sit.evaluate(text, NEAR, RULES)
    if setting != "named":
        return []
    found = sit.evaluate(text, NAMED, RULES)
    found = [m for m in found if not published_only(sentence_around(text, m["start"]))]
    return sorted(found + sit.evaluate(text, TAGS, RULES), key=lambda m: m["start"])


def passages_in(blocks, setting, plain=False):
    texts = [b.plain if plain else b.text for b in blocks]
    text, starts = "\n".join(texts), [0]
    for t in texts[:-1]:
        starts.append(starts[-1] + len(t) + 1)
    found = {}
    for m in matches_for(text, setting):
        index = max(i for i, s in enumerate(starts) if s <= m["start"])
        if index not in found:
            reason, process = reason_for(m, text)
            found[index] = Passage(blocks[index].text, blocks[index].where, reason, process, index)
    return list(found.values())


def judge(doc, setting):
    """The answer from the content and the label alone."""
    result = Result("go", label=doc.label, unread=doc.unread)
    result.passages = passages_in(doc.blocks, setting)
    tables = {i for i, b in enumerate(doc.blocks) if b.table}
    if tables:
        plain = {p.block for p in passages_in(doc.blocks, setting, plain=True)}
        result.missed_by_plain_rule = len({p.block for p in result.passages} & tables - plain)
    confidential = doc.label == "Confidential"
    if result.passages or (setting == "label" and confidential):
        result.verdict = "stop"
    elif doc.unread or confidential:
        result.verdict = "person"
    return result


def check_file(filename, data, setting):
    return judge(extract.read(filename, data), setting)


def one_letter_apart(a, b):
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long = sorted((a, b), key=len)
    return any(long[:i] + long[i + 1:] == short for i in range(len(long)))


def receiver_problems(recipient, project):
    domain = recipient.rsplit("@", 1)[-1].lower()
    partners = {p["domain"]: p for p in FIRM["partners"]}
    if domain in FIRM["web_assistants"]:
        return [f"{domain} is an assistant on the web that the firm has not approved, so it counts as outside"]
    if domain in FIRM["free_mail"]:
        return [f"{domain} is a free mail service, not a partner's own address"]
    partner = partners.get(domain)
    if not partner:
        for real in [FIRM["domain"], *partners]:
            if one_letter_apart(domain, real):
                return [f"{domain} is one letter different from {real}"]
        return [f"there is no agreement with {domain}"]
    if partner["ended"]:
        return [f"the confidentiality agreement with {partner['name']} ended on {partner['ended']}"]
    if partner["project"] != project:
        return [f"the agreement with {partner['name']} covers the project “{partner['project']}” only, not “{project}”"]
    return []


def approver_for(process, site, sender):
    """The first owner of the process at the site who is still here and is not the sender."""
    open_account, own = None, False
    for key in FIRM["owners"][process][site]:
        person = FIRM["people"][key]
        if person.get("left"):
            if person["account_open"]:
                open_account = (f"{person['name']} left in {person['left']} and the account still works. "
                                "Nothing was sent to that mailbox. The account needs closing.")
            continue
        if key == sender:
            own = True
            continue
        return {"name": person["name"], "role": person["role"], "process": process, "site": site,
                "sender_skipped": own}, open_account
    return None, open_account


def check_send(spec, data, sender, recipient, project, site, setting):
    result = check_file(f"{spec['title']}.{spec['kind']}", data, setting)
    result.inside = recipient.rsplit("@", 1)[-1].lower() == FIRM["domain"]
    if result.inside:
        result.verdict = "go"
        return result
    result.receiver_problems = receiver_problems(recipient, project)
    if recipient.lower() in FIRM["export_check_readers"]:
        who = FIRM["export_contact"]
        result.notes.append(f"The reader may fall under export rules. Ask {who['name']}, {who['role']}. "
                            "This tool decides nothing about that.")
        if result.verdict == "go":
            result.verdict = "person"
    if result.receiver_problems:
        result.verdict = "stop"
    if result.verdict != "go" and (result.passages or not result.receiver_problems):
        process = result.passages[0].process if result.passages else PROCESS_OF_PROJECT.get(project, "Firing")
        result.approver, result.open_account = approver_for(process, site, sender)
    return result


def as_dict(result):
    return asdict(result)
