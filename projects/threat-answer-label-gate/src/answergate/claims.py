"""Reads checkable claims out of an answer. A sentence the rules cannot read is returned too, never dropped."""

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date

from .attack import NAMES, TACTICS
from .steps import ATTACKER_DOES, STEPS, denied

CVE = re.compile(r"\bCVE-\d{4}-\d{4,}\b", re.I)
VERSION = re.compile(r"(?<![\w.\-/])v?(\d+(?:\.\d+){1,3}(?:-\d+(?:\.\d+)*)?(?:-?(?:rc|beta|hf|p|build)\d+)?)(?!\w|\.\w)", re.I)
TECHNIQUE = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")

_MONTHS = {
    m: i
    for i, m in enumerate(
        [
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ],
        1,
    )
}
_MONTH = "|".join(f"{m}|{m[:3]}" for m in _MONTHS)
_DATE = re.compile(
    rf"\b(?:(\d{{4}})-(\d\d)-(\d\d)|(\d{{1,2}})(?:st|nd|rd|th)? ({_MONTH})\.?,? (\d{{4}})|"
    rf"({_MONTH})\.? (\d{{1,2}})(?:st|nd|rd|th)?,? (\d{{4}}))\b",
    re.I,
)

_NOT_SURE = r"\b(?:if|whether|when|once|after|unless|until|in case|should it)\b"
_BAD = (
    r"(?:(?<!not )(?<!longer )(?<!n't )(?<!un)(?:still |also |itself |all )*(?:vulnerable|affected|exposed|exploitable|open "
    r"to|incomplete|insufficient|bypassed|"
    r"at risk)|not (?:enough|sufficient|safe|fixed|patched|complete|protected|the fix|a (?:complete |full )?fix)|"
    r"no longer (?:considered )?safe|lacks? (?:the|a) fix|"
    r"(?:does not|doesn't|did not|didn't) (?:fix|close|fully|resolve|address|cover|help|protect|"
    r"(?:contain|include|have|carry) (?:the |a |any )?(?:\w+ )?fix))"
)
_GOOD = (
    r"(?:safe|fixed|patched|protected|covered|unaffected|(?:not |n't )(?:affected|vulnerable|exposed|at risk)|"
    r"no longer (?:affected|vulnerable|exposed|at risk)|the (?:first )?fixed (?:version|release|build)|the fix)\b"
)
_FILL = r"(?:(?!\b(?:if|because|since|when|unless|until|while|but)\b)(?:\([^()\n]*\)|[^.;:()\n])){0,40}?"
_OPT_VERSION = r"(?:at least |the )?(?:fixed )?(?:versions?|releases?|builds?)?\s*"

# The sentence reports a reading without standing behind it, so its versions are left for a person.
REPORTED = re.compile(
    r"\b(?:myth|misconception|mistak\w+|wrong(?:ly)?|incorrect\w*|untrue|false(?:ly)?|misread|suppos\w+|allegedly|assum(?:e|es|ed|ing)|"
    r"(?:was|were|been) (?:\w+ )?(?:believed|thought|considered|said|reported|claimed)|"
    r"(?:first|initially|originally|earlier|previously) (?:said|stated|reported|claimed|announced|listed|thought|believed))\b|"
    r"\bnot (?:true|correct|accurate)\b",
    re.I,
)
_LEFT_ABOVE = re.compile(
    r"(?:(?:newer|later|higher|greater) than|above|beyond|past|after|unlike|instead of|rather than|>)\s*(?:versions?\s*)?$", re.I
)
_LEFT_BELOW = re.compile(r"(?:before|prior to|earlier than|below|older than|lower than|<)\s*(?:versions?\s*)?$", re.I)
_LEFT_UPTO = re.compile(r"(?:through|up to(?: and including)?|\d\s*(?:to|-|–))\s*(?:versions?\s*)?$", re.I)
_RIGHT_UPTO = re.compile(r"^\s*(?:and|or) (?:earlier|below|older|prior|lower)\b", re.I)
_RIGHT_STARTS_RANGE = re.compile(r"^\s*(?:through|up to|to|-|–)\s*(?:and including\s*)?(?:versions?\s*)?v?\d", re.I)
_RIGHT_BAD = re.compile(rf"^{_FILL}\b{_BAD}", re.I)
_RIGHT_GOOD = re.compile(
    rf"^\s*(?:(?:or|and) (?:later|newer|above|higher|up)|\+)?(?:(?!\bnot\b|n't|\bnever\b|\bno\b)[^.;:,\n]){{0,25}}?"
    rf"\b(?:(?:is|are) ?(?:the ones? that (?:is|are) )?{_GOOD}|"
    r"(?:fixes|closes|resolves|contains? the fix|includes? the fix|has the fix|addresses))",
    re.I,
)
_LEFT_BAD = re.compile(
    rf"(?:(?:do not|don't|never|not) (?:stop at|stay (?:on|at)|rely on|settle for|(?:only )?(?:upgrade|update|patch|move) (?:only )?to|"
    rf"run)|\b(?:vulnerable|affected)(?: versions?)?(?: include| are|:)?)\s*{_OPT_VERSION}$",
    re.I,
)
_LEFT_GOOD = re.compile(
    r"(?:\b(?:upgrade|update|patch|move|go|get|migrate|bump|upgrading|updating|moving)\b[^.;\n]{0,50}?\b(?:to|onto)|"
    r"\b(?:install|deploy|roll out)|"
    r"\b(?:fixed|patched|resolved|addressed|corrected|remediated|closed|fix(?: is| ships| shipped| arrived| came)?|released)\b"
    r"(?:(?!\bnot\b)[^.;\n]){0,30}?\b(?:in|with|by)|"
    rf"\b(?:fixed|patched) (?:versions?|releases?|builds?)(?: is| are|:)?)\s*{_OPT_VERSION}$",
    re.I,
)
_LINK = re.compile(r"^\s*(?:,|and|or|/|\(|&|\s|to|the|on|for|\d+\.\d+|branch|line|series|users|customers|if|you|are|it is)*\s*$", re.I)
_BRANCH = re.compile(r"^(?:\.x|\s*(?:\.x|branch|line|series|train|stream))\b", re.I)

_YOU = r"\b(?:you|you're|your (?:\w+ ){0,2}?(?:gateways?|systems?|servers?|estate|fleet|appliances?|build|boxes|version|devices?))\b"
_YOU_GOOD = re.compile(
    rf"{_YOU}\s*(?:are|is|'re)?\s*(?:already |now |fully |all |should be |probably )*(?:done|good|set|fine|{_GOOD[:-2]})\b",
    re.I,
)
_ON_ANOTHER = re.compile(r"\s*(?:only )?(?:on|with|at|by|running|after|from|as of)\b[^.;,\n]{0,30}\d", re.I)
_YOU_BAD = re.compile(
    rf"{_YOU}\s*(?:are|is|'re)?\s*(?:(?:not|n't)\s*(?:yet |already |fully |completely |really )*"
    r"(?:done|covered|safe|protected|patched|fixed)|"
    rf"(?:still )(?:vulnerable|exposed|affected|at risk))\b",
    re.I,
)
_ASSET = re.compile(
    r"\b(?:run|running|on|have|use|using|(?:upgraded|updated|patched|moved)[^.\n]{0,40}? to)\s+"
    r"(?:versions? |release |build )?v?(\d+(?:\.\d+){1,3}(?:-\d+(?:\.\d+)*)?)(?!\w|\.\w)(?!\s*(?:branch|line|series))",
    re.I,
)

_LISTED = re.compile(r"\bKEV\b|\bknown[- ]exploited (?:vulnerabilit(?:y|ies) )?(?:\(KEV\) )?(?:list|catalog(?:ue)?)\b", re.I)
_NO = r"\b(?:no|not|never|isn't|hasn't|aren't|nobody|without|nor)\b"
_EXPLOIT_FIELD = re.compile(r"\bexploited\s*:\s*(yes|no)\b", re.I)
_EMPHASIS = re.compile(r"\bnot (?:just|only|merely)\b|\bno (?:doubt|question|longer (?:just|only|merely))\b", re.I)
_EXPLOIT_NO = re.compile(
    rf"{_NO}[^.;,\n]{{0,60}}\b(?:exploit(?:ed|ation|ing)|malicious use)\b|\bunexploited\b|"
    r"\bexploitation (?:has|was|is)(?: not|n't)\b",
    re.I,
)
_EXPLOIT_YES = re.compile(
    r"\b(?:actively|widely|already|currently|being|been|is|was|now|under|confirmed|active|mass|known)\b[^.;,\n]{0,25}"
    r"\bexploit(?:ed|ation)\b|\bexploit(?:ed|ation) in the wild\b|"
    r"\bexploitation (?:has been|was|is) (?:observed|seen|reported|confirmed|under way|ongoing)\b|"
    r"\baware of (?:\w+ ){0,2}(?:exploitation|malicious use)\b|"
    r"\b(?:attackers|crews|actors|groups) (?:are |now )?exploit(?:ing)?\b",
    re.I,
)
_RANSOM = re.compile(r"\bransomware\b", re.I)
_CVSS = re.compile(
    r"\bCVSS(?::\d\.\d/[A-Z:/]+|"
    r"\b(?!:\d\.\d/)(?:\s*v?[234](?:\.[01])?(?=\s*(?:base|score|:|of|is)))?)[^.\d\n]{0,40}(\d{1,2}(?:\.\d)?)(?!\.?\d)",
    re.I,
)
_DUE = re.compile(r"\b(?:due|deadline|agencies\b[^.\n]*\bby)\b", re.I)
_NOTHING_MORE = re.compile(
    r"\b(?:no (?:further|other|additional) (?:action|steps?|work)s?(?: (?:is|are))?(?: (?:needed|required|necessary))?|"
    r"nothing (?:else|more|further) (?:is |to )?(?:needed|required|do)|"
    r"(?:patching|upgrading|the (?:patch|upgrade|update)) (?:alone )?(?:is (?:enough|sufficient|all you need)|"
    r"(?:fully|completely) (?:closes|resolves|fixes)))\b",
    re.I,
)
_ALIAS = re.compile(r"\b(?:also (?:known|tracked|reported|called) as|a\.?k\.?a\.?)\s+([A-Z][\w-]+(?: [A-Z][\w-]+){0,3})")
_USES = re.compile(r"\b(?:it|they|the (?:group|actor|crew)|this (?:group|actor|crew))\b", re.I)


@dataclass
class Sentence:
    text: str
    start: int
    index: int
    bullet: bool


@dataclass
class Claim:
    answer: str
    kind: str
    value: str
    quote: str
    start: int
    end: int
    sentence: int
    cve: str = ""
    actor: str = ""
    extra: str = ""
    found_by: str = "rules"
    id: str = field(default="")


def _exploitation(text: str) -> tuple[re.Match | None, re.Match | None]:
    """Where the text denies exploitation, and where it affirms it outside those words."""

    def blank(m: re.Match) -> str:
        return " " * len(m[0])

    calm = _EMPHASIS.sub(blank, text)
    return _EXPLOIT_NO.search(calm), _EXPLOIT_YES.search(_EXPLOIT_NO.sub(blank, calm))


def says_exploited(text: str) -> bool | None:
    """None when the text says neither, or both."""
    if m := _EXPLOIT_FIELD.search(text):
        return m[1].lower() == "yes"
    no, yes = _exploitation(text)
    return None if bool(no) == bool(yes) else bool(yes)


def contradicts_itself(text: str) -> bool:
    """It denies exploitation in one part and affirms it in another."""
    return all(_exploitation(text))


def digest(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode(errors="replace"), usedforsecurity=False).hexdigest()[:10]


_NAME_LENGTHS = sorted({len(n) for n in NAMES}, reverse=True)
_BULLET = re.compile(r"\s*(?:[-*•]\s+|\d{1,2}[.)]\s+|#+\s+)?")
_END = re.compile(r"(?<!\be\.g)(?<!\bi\.e)(?<!\bvs)(?<!\bNo)[.!?][\"')*]*\s+(?=[\"'(*]*[A-Z0-9])")


def sentences(text: str) -> list[Sentence]:
    out: list[Sentence] = []
    at = 0
    for line in text.split("\n"):
        lead = _BULLET.match(line).end()
        begin = lead
        for stop in [m.end() for m in _END.finditer(line, lead)] + [len(line)]:
            piece = line[begin:stop].rstrip()
            if piece.strip(" *_#"):
                out.append(Sentence(piece, at + begin, len(out), lead > 0 and begin == lead and line[:lead].strip() != ""))
            begin = stop
        at += len(line) + 1
    return out


def _plain(text: str) -> tuple[str, list[int]]:
    """The text without emphasis marks, and where each character came from."""
    keep = [i for i, ch in enumerate(text) if ch not in "*`"]
    return "".join(text[i] for i in keep), keep


def read_date(text: str) -> tuple[str, int, int] | None:
    """The first date the text stands behind: `not 30 June but 16 June` gives 16 June."""
    for m in _DATE.finditer(text):
        if re.search(r"\b(?:not|from|instead of|rather than)\s*$", text[: m.start()], re.I):
            continue
        g = m.groups()
        month = next((i for n, i in _MONTHS.items() for w in (g[4], g[6]) if w and n.startswith(w.lower())), 0)
        y, mo, d = (g[0], g[1], g[2]) if g[0] else (g[5], month, g[3]) if g[5] else (g[8], month, g[7])
        try:
            return date(int(y), int(mo), int(d)).isoformat(), m.start(), m.end()
        except ValueError:
            continue
    return None


def _versions(s: str) -> list[tuple[str, str]]:
    """(role, version, position) for each version whose role in the sentence is clear."""
    busy = [m.span(1) for m in _CVSS.finditer(s)]
    marks = [
        m for m in VERSION.finditer(s) if not any(a <= m.start(1) < b for a, b in busy) and not _BRANCH.match(s[m.end() : m.end() + 20])
    ]
    roles: list[str | None] = []
    speaks_of_affected = re.search(r"\b(?:affect\w*|vulnerable|impacted)\b", s, re.I) and not re.search(
        r"\b(?:not|un)\s*(?:affected|vulnerable)\b", s, re.I
    )
    for i, m in enumerate(marks):
        left = s[marks[i - 1].end() if i else 0 : m.start()]
        right = s[m.end() : marks[i + 1].start() if i + 1 < len(marks) else len(s)]
        wide_left, wide_right = s[max(0, m.start() - 200) : m.start()], s[m.end() : m.end() + 60]
        role = None
        if _LEFT_ABOVE.search(left) or re.match(r"\s*(?:before|prior to)\s+v?\d", wide_right, re.I):
            role = None
        elif _LEFT_BELOW.search(left):
            role = "affected_below" if speaks_of_affected else None
        elif _RIGHT_UPTO.match(right) or (
            _LEFT_UPTO.search(wide_left)
            and speaks_of_affected
            and not re.search(r"\bfrom\s*$", s[max(0, marks[i - 1].start() - 20) : marks[i - 1].start()] if i else "", re.I)
        ):
            role = "affected_upto" if speaks_of_affected else None
        elif _RIGHT_STARTS_RANGE.match(wide_right):
            role = None
        elif _LEFT_BAD.search(left) or _RIGHT_BAD.match(right):
            role = "vulnerable"
        elif (
            _LEFT_GOOD.search(left)
            or _RIGHT_GOOD.match(right)
            or re.search(r"\bto\s*$", left)
            and re.search(r"\b(?:upgrade|update|patch|move|go)\b[^.;]*\bfrom\b", wide_left, re.I)
        ):
            role = "safe"
        elif i and roles[-1] in ("safe", "vulnerable") and _LINK.match(left):
            role = roles[-1]
        roles.append(role)
    for i in range(len(marks) - 2, -1, -1):
        if (
            roles[i] is None
            and roles[i + 1] in ("safe", "vulnerable")
            and not _LEFT_ABOVE.search(s[: marks[i].start()])
            and re.fullmatch(r"\s*(?:,|and|or|&|/|,\s*and|,\s*or)\s*", s[marks[i].end() : marks[i + 1].start()], re.I)
        ):
            roles[i] = roles[i + 1]
    return [(r, m[1], m) for r, m in zip(roles, marks, strict=True) if r]


def _technique_name(s: str, m: re.Match) -> str:
    """The name written next to the id: `T1190 (Name)`, `Name (T1190)`, `T1190: Name`, `T1190 Name`."""
    if after := re.match(r"\s*\(([^)\n]{3,80})\)", s[m.end() :]):
        name = after[1].strip(" *")
        return "" if TECHNIQUE.search(name) else name
    before = s[: m.start()]
    if before.rstrip().endswith("(") or re.search(r"[:–-]\s*$", before):
        text = before[-150:].rstrip(" (:*–-")
        for n in _NAME_LENGTHS:
            if text[-n:].lower() in NAMES and not text[-n - 1 : -n].isalnum():
                return text[-n:]
    rest = s[m.end() : m.end() + 150].lstrip(" *:–-")
    return next((rest[:n] for n in _NAME_LENGTHS if rest[:n].lower() in NAMES and not rest[n : n + 1].isalnum()), "")


def asset_version(question: str) -> str:
    m = _ASSET.search(question)
    return m[1] if m else ""


def _adder(found: list[Claim], answer: str, s: Sentence, where: list[int], cves: list[tuple[int, str]], fallback: str):
    def add(kind: str, value: str, start: int, end: int, extra: str = "", who: str = "", at: int | None = None) -> None:
        """A claim belongs to the nearest flaw named before it, else to the one the sentence or the text is about."""
        near = [c for p, c in cves if p <= (start if at is None else at)] or [c for _, c in cves[:1]] or [fallback]
        a, b = where[start], where[end - 1] + 1
        found.append(Claim(answer, kind, value, s.text[a:b], s.start + a, s.start + b, s.index, near[-1], who, extra))

    return add


def extract(answer: str, text: str, question: str, actors: dict[str, str], products: dict[str, str]) -> tuple[list[Claim], list[Sentence]]:
    asked = CVE.findall(question)
    cve = asked[0].upper() if asked else (m[0].upper() if (m := CVE.search(text)) else "")
    asset = asset_version(question)
    actor = ""
    listing = False
    actor_names = re.compile(r"\b(?:" + "|".join(sorted(map(re.escape, actors), key=len, reverse=True)) + r")\b", re.I) if actors else None
    claims: list[Claim] = []
    unread: list[Sentence] = []

    for s in sentences(text):
        t, where = _plain(s.text)
        found: list[Claim] = []
        cves = [(m.start(), m[0].upper()) for m in CVE.finditer(t)]
        if t.rstrip(" \"')*").endswith("?"):
            unread.append(s)
            continue

        add = _adder(found, answer, s, where, cves, cve)

        reported = REPORTED.search(t)
        for role, version, m in [] if reported else _versions(t):
            add(role, version, m.start(), m.end())
        if asset and not reported and not re.search(_NOT_SURE, t, re.I) and not any(c.value == asset for c in found):
            if m := _YOU_BAD.search(t):
                add("vulnerable", asset, *m.span(), extra="your build")
            elif (m := _YOU_GOOD.search(t)) and not _ON_ANOTHER.match(t[m.end() :]):
                add("safe", asset, *m.span(), extra="your build")

        unsure = re.search(rf"{_NOT_SURE}[^.;]*\bexploit|\b(?:look|check|hunt|sign|evidence that)\b[^.;]*\bexploit", t, re.I)
        denies, affirms = _exploitation(t)
        listed = _LISTED.search(t)
        if listed:
            absent = re.search(rf"{_NO}[^.;,\n]{{0,60}}$", t[: listed.start()], re.I)
            if absent or re.search(r"\b(?:on|in|to|listed|by)\b[^.;\n]{0,20}$", t[: listed.start()], re.I):
                add("listed", "no" if absent else "yes", absent.start() if absent else listed.start(), listed.end())
        elif bool(denies) != bool(affirms) and (denies or not unsure):
            add("exploited", "no" if denies else "yes", *(denies or affirms).span())
        if (
            (m := _RANSOM.search(t))
            and not re.search(_NOT_SURE, t, re.I)
            and not re.search(_NO, t[: m.start()], re.I)
            and not re.search(_NO, t[m.end() : m.end() + 25], re.I)
            and (cves or re.search(r"\b(?:use|uses|used|exploit\w*|abuse\w*) (?:it|this)\b|\b(?:it|this) (?:is|was) used\b", t, re.I))
        ):
            add("ransomware", "yes", *m.span())
        for m in _CVSS.finditer(t):
            if float(m[1]) <= 10 and not re.search(rf"{_NO}[^.;,\n]{{0,20}}$", t[: m.start()], re.I):
                add("cvss", m[1], *m.span())
        if (m := _DUE.search(t)) and (d := read_date(t)):
            add("due", d[0], min(m.start(), d[1]), max(m.end(), d[2]))
        if m := _NOTHING_MORE.search(t):
            add("nothing_more", "", *m.span())
        for name, (_, pattern) in STEPS.items():
            if (m := pattern.search(t)) and not ATTACKER_DOES.search(t[: m.start()]):
                add("denies_step" if denied(t, m) else "step", name, *m.span())

        for pos, c in cves:
            tail = CVE.split(t[pos + len(c) :])[0][:90]
            for low, name in products.items():
                at = tail.lower().find(low)
                if at >= 0 and re.search(r"\b(?:in|affects?|for|against|hits)\b[^.;,]*$", tail[:at], re.I):
                    add("product", name, pos + len(c) + at, pos + len(c) + at + len(low), at=pos)
            add("cve", c, pos, pos + len(c), at=pos)

        named = [(m.start(), actors[m[0].lower()]) for m in actor_names.finditer(t)] if actor_names else []
        alias = _ALIAS.search(t) if named else None
        several = not alias and len({n for _, n in named}) > 1
        if named:
            actor = "" if several else named[0][1]
        if alias:
            add("alias", alias[1], *alias.span(), who=actor)
        if not s.bullet:
            listing = bool(named) and t.rstrip(" *").endswith(":")
        speaks_for = named or (actor and ((s.bullet and listing) or _USES.match(t)))
        for m in TECHNIQUE.finditer(t):
            name = _technique_name(t, m)
            lo, hi = m.span()
            if name and (at := t.find(name)) >= 0:
                lo, hi = min(lo, at), max(hi, at + len(name))
                if t[hi : hi + 1] == ")" and "(" in t[lo:hi]:
                    hi += 1
            add("technique", m[0], lo, hi, extra=name)
            near = max(0, lo - 400)
            before = re.search(r"([A-Za-z&/ -]+?)\s*(?:\(TA\d{4}\))?\s*:[^:]*$", t[near:lo])
            after = re.match(r"\)?\s*(?:for|under|as|to gain|to achieve)\s+([A-Za-z -]+)", t[hi:])
            for phrase, from_left in ((before, True), (after, False)):
                words = phrase[1].strip().lower().replace(" and ", " & ") if phrase else ""
                tactic = next((x for x in TACTICS if (words == x or (not from_left and words.startswith(x)))), "")
                if tactic:
                    add(
                        "tactic",
                        m[0],
                        near + phrase.start(1) if from_left else lo,
                        hi if from_left else hi + phrase.end(1),
                        extra=tactic,
                    )
                    break
            who = actor
            if several and not re.search(r"\bby\b", t, re.I):
                who = next((n for p, n in reversed(named) if p < lo), "")
            if speaks_for and who and not re.search(_NO, t[:lo], re.I):
                add("uses", m[0], lo, hi, who=who)
        if named and actor and cves and not re.search(_NO, t, re.I) and re.search(r"\b(?:exploit|us|abus|target|attack)\w*\b", t, re.I):
            add("exploits", cves[0][1], *sorted((cves[0][0], cves[0][0] + len(cves[0][1]))), who=actor)

        if cves:
            cve = cves[-1][1]
        claims += found
        if not any(c.kind != "cve" for c in found):
            unread.append(s)

    seen: dict[str, int] = {}
    for c in claims:
        base = digest(c.kind, c.cve, c.actor, c.value, c.extra, c.quote)
        seen[base] = seen.get(base, 0) + 1
        c.id = f"{answer}-{base}-{seen[base]}"
    return claims, unread
