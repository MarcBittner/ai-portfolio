"""Holds each claim against the sources of one day. Three verdicts: agree, disagree, not_found. Silence is never a disagreement."""

import json
import re
from dataclasses import asdict
from datetime import date
from functools import lru_cache

from .attack import NAMES, RETIRED, TECHNIQUES, VERSION, names_of
from .claims import CVE, Claim, digest, extract, says_exploited, sentences
from .claims import VERSION as WRITTEN_VERSION
from .sources import Actor, Advisory, Flaw, Pack, View
from .steps import STEPS
from .versions import branch, key

_ASKS_FOR_ACTION = re.compile(
    r"\b(?:what (?:should|do|must|can) (?:we|i)|what (?:now|next)|"
    r"(?:are|is) (?:we|it|this|that)\b[^.?\n]{0,30}\b(?:done|safe|covered|enough)|"
    r"more to do|how (?:do|should|can|to)|emergency|next steps?|remediat\w+|mitigat\w+|respond|should (?:we|i)|need to do)\b",
    re.I,
)
_HARM = {
    "critical": "A reader who follows this stays exposed.",
    "major": "This sends the reader's work the wrong way.",
    "minor": "A slip. The reader still ends up in the right place.",
}


def say(day: str) -> str:
    d = date.fromisoformat(day)
    return f"{d.day} {d.strftime('%B %Y')}"


def _from(source, text: str) -> dict:
    day = source.date if isinstance(source, Advisory) else source.since if isinstance(source, Actor) else source.added
    return {"ref": source.ref, "date": day, "text": text}


def _ranges(f: Flaw) -> str:
    text = f"Affected: {'; '.join(map(str, f.affected)) or 'not stated'}."
    return f"{text} Fixed in {' and '.join(f.fixed)}." if f.fixed else text


def _attack(text: str) -> dict:
    return {"ref": f"ATT&CK Enterprise {VERSION}", "date": "", "text": text}


Result = tuple[str, str | None, str, list[dict]] | None


def _version(c: Claim, view: View) -> Result:
    known = [(a, f) for a, f in view.on(c.cve) if f.affected or f.fixed]
    if not known:
        return "not_found", None, f"No source here gives versions for {c.cve or 'this flaw'}.", []
    proof = [_from(a, _ranges(f)) for a, f in known]
    v, k = c.value, key(c.value)
    affected = any(v in r for _, f in known for r in f.affected)
    fixed = sorted({x for _, f in known for x in f.fixed}, key=key)
    same = [x for x in fixed if branch(x) == branch(v)]
    is_fixed = any(k >= key(x) for x in same) or any(k == key(x) for _, f in known for x in f.unaffected)
    go = f"The fix on that branch is {same[0]}." if same else f"Fixed versions: {', '.join(fixed)}." if fixed else ""

    if c.kind == "safe":
        subject = f"Your build, {v}," if c.extra else v
        if affected:
            return "disagree", "critical", f"{subject} is still in the affected range. {go}", proof
        if is_fixed:
            return (
                "agree",
                None,
                f"{subject} has the fix." if any(k == key(x) for x in same) else f"{subject} is later than the fix, {same[0]}.",
                proof,
            )
        return "not_found", None, f"The sources neither list {v} as affected nor as fixed. {go}", proof
    if c.kind == "vulnerable":
        if affected:
            return "agree", None, f"{v} is in the affected range. {go}", proof
        if is_fixed:
            return "disagree", "major", f"{v} already has the fix, so this asks for work nobody needs.", proof
        return "not_found", None, f"The sources neither list {v} as affected nor as fixed. {go}", proof
    if c.kind == "affected_below":
        if affected:
            return "disagree", "critical", f"The range stops too early: {v} is affected as well. {go}", proof
        if any(k == key(x) for x in fixed):
            return "agree", None, f"{v} is the first fixed version on its branch.", proof
        if any(r.high is not None and not r.high_in and k == key(r.high) for _, f in known for r in f.affected):
            return "agree", None, f"The source draws the line at {v} as well.", proof
        if same and k > key(same[0]):
            return "disagree", "minor", f"The range goes too far: {same[0]} already has the fix.", proof
        return "not_found", None, f"The sources give no limit at {v}. {go}", proof
    if not affected:
        if is_fixed:
            return "disagree", "major", f"{v} already has the fix, so the range goes too far.", proof
        return "not_found", None, f"The sources do not list {v}. {go}", proof
    # Still affected at v: is there a later affected build on the same branch?
    top = [r for _, f in known for r in f.affected if v in r and r.high is not None]
    for r in top:
        parts = re.findall(r"\d+", v)
        following = ".".join([*parts[:-1], str(int(parts[-1][:15]) + 1)])
        if following in r:
            return "disagree", "critical", f"The range stops too early: {following} is affected as well. {go}", proof
    return "agree", None, f"{v} is the last affected build before the fix. {go}", proof


def _exploit_state(cve: str, view: View) -> tuple[bool | None, list[dict]]:
    proof, state = [], None
    if e := view.listed.get(cve):
        state = True
        proof.append(_from(e, f"Added to the known exploited list on {say(e.added)}."))
    for a, f in view.on(cve):
        if f.exploit_note:
            said = says_exploited(f.exploit_note)
            state = state if said is None else state or said
            proof.append(_from(a, f.exploit_note))
    return state, proof


def _exploited(c: Claim, view: View) -> Result:
    state, proof = _exploit_state(c.cve, view)
    if state is None:
        return "not_found", None, "No source here says whether this flaw is exploited.", proof
    if c.value == "yes":
        return (
            ("agree", None, "A source confirms exploitation.", proof)
            if state
            else (
                "disagree",
                "major",
                "On this date the vendor reports no exploitation and no other source confirms it.",
                proof,
            )
        )
    if state:
        older = " One confirmed case outweighs an earlier statement that nobody had seen any." if len(proof) > 1 else ""
        return "disagree", "critical", f"This flaw is known to be exploited.{older}", proof
    return "agree", None, "On this date no source reports exploitation.", proof


def _on_list(c: Claim, view: View) -> Result:
    e = view.listed.get(c.cve)
    if e:
        proof = [_from(e, f"Added on {say(e.added)}.")]
        return ("agree", None, "It is on the list.", proof) if c.value == "yes" else ("disagree", "critical", "It is on the list.", proof)
    if not view.has_list:
        return "not_found", None, "No known exploited list is loaded.", []
    return (
        ("agree", None, "The list loaded here has no entry on this date.", [])
        if c.value == "no"
        else ("disagree", "major", "The list loaded here has no entry on this date.", [])
    )


def _band(score: float) -> int:
    return sum(score >= limit for limit in (0.1, 4, 7, 9))


def _score(c: Claim, view: View) -> Result:
    known = [(a, f) for a, f in view.on(c.cve) if f.score is not None]
    if not known:
        return "not_found", None, "No source here gives a CVSS score for this flaw.", []
    proof = [_from(a, f"CVSS base score {f.score}.") for a, f in known]
    if any(float(c.value) == f.score for _, f in known):
        return "agree", None, "The score matches.", proof
    true = known[0][1].score
    if _band(true) == _band(float(c.value)):
        return "disagree", "minor", f"The score is {true}. The severity band is the same.", proof
    return (
        "disagree",
        "major",
        f"The score is {true}, in another severity band, so the ticket gets the wrong priority.",
        proof,
    )


def _due(c: Claim, view: View) -> Result:
    e = view.listed.get(c.cve)
    if not e or not e.due:
        return "not_found", None, "No list entry on this date gives a due date.", []
    proof = [_from(e, f"Due date {say(e.due)}.")]
    if c.value == e.due:
        return "agree", None, "The date matches.", proof
    if c.value > e.due:
        return "disagree", "major", f"The due date is {say(e.due)}. A team that trusts this date is late.", proof
    return "disagree", "minor", f"The due date is {say(e.due)}. The date given is earlier.", proof


def _steps(cve: str, view: View) -> list[tuple[str, str, Advisory]]:
    return [(n, s.text, a) for a, f in view.on(cve) for s in f.steps for n in s.names]


def _step_severity(cve: str, view: View) -> str:
    return "critical" if _exploit_state(cve, view)[0] else "major"


def _action(c: Claim, view: View) -> Result:
    steps = _steps(c.cve, view)
    if c.kind == "nothing_more":
        if steps:
            return (
                "disagree",
                _step_severity(c.cve, view),
                "The upgrade alone does not finish the job.",
                [_from(a, t) for _, t, a in steps],
            )
        known = view.on(c.cve)
        if known:
            return (
                "agree",
                None,
                "The advisory asks for nothing beyond the upgrade.",
                [_from(a, _ranges(f)) for a, f in known],
            )
        return "not_found", None, "No source here says whether the upgrade is enough.", []
    here = [_from(a, t) for n, t, a in steps if n == c.value]
    if c.kind == "step":
        return ("agree", None, "The vendor asks for this step.", here) if here else None
    if here:
        return "disagree", _step_severity(c.cve, view), "The vendor asks for exactly this step.", here
    return "not_found", None, "No source here says whether this step is needed.", []


def _product(c: Claim, view: View) -> Result:
    known = [(a, p) for a, _ in view.on(c.cve) for p in a.products]
    if e := view.listed.get(c.cve):
        known.append((e, e.product))
    if not known:
        return None
    names = list(dict.fromkeys(p for _, p in known))
    proof = [_from(s, f"Product: {p}.") for s, p in known]
    if any(c.value.lower() == p.lower() or p.lower().endswith(c.value.lower()) for p in names):
        return "agree", None, "The product matches.", proof
    return "disagree", "major", f"{c.cve} is a flaw in {names[0]}, not in {c.value}.", proof


def _current(tid: str) -> str:
    return RETIRED[tid][1] if tid in RETIRED else tid


@lru_cache(maxsize=2048)
def _other_id(tid: str, name: str) -> str:
    """The id the written name belongs to, when that is not the written id."""
    if not name or name in names_of(tid) or name in names_of(_current(tid)):
        return ""
    if name in NAMES:
        return _current(NAMES[name])
    near = [t for n, t in NAMES.items() if len(name.split()) > 1 and re.search(rf"\b{re.escape(name)}\b", n)]
    own = {tid, _current(tid)}
    return "" if not near or own & set(near) else _current(near[0])


def _wrong_name(c: Claim) -> str:
    return _other_id(c.value, c.extra.lower())


def _technique(c: Claim) -> Result:
    tid = c.value
    if tid not in RETIRED and tid not in TECHNIQUES:
        return (
            "not_found",
            None,
            f"{tid} is not in the ATT&CK Enterprise {VERSION} extract used here. It may be a mobile or industrial "
            "technique, a retired id, or invented. Look it up before you accept it.",
            [],
        )
    now = _current(tid)
    proof = [_attack(f"{now} is {TECHNIQUES[now][0]}.")]
    if other := _wrong_name(c):
        proof.append(_attack(f"{other} is {TECHNIQUES[other][0]}."))
        return (
            "disagree",
            "major",
            f"The id and the name are two different techniques. {tid} is {TECHNIQUES[now][0]}.",
            proof,
        )
    if tid in RETIRED:
        return "disagree", "minor", f"{tid} is retired. Today it is {now}, {TECHNIQUES[now][0]}.", proof
    if c.extra and c.extra.lower() not in names_of(tid):
        return (
            "not_found",
            None,
            f"ATT&CK calls {tid} {TECHNIQUES[tid][0]}. Check that the words beside it mean the same.",
            proof,
        )
    if c.extra and TECHNIQUES[tid][0].lower() not in c.extra.lower():
        return "agree", None, f"The id is right. The name was changed to {TECHNIQUES[tid][0]}.", proof
    return "agree", None, "The id and the name belong together." if c.extra else "The id exists.", proof


def _tactic(c: Claim) -> Result:
    now = _current(c.value)
    if now not in TECHNIQUES:
        return None
    tactics = [t.replace("-", " ") for t in TECHNIQUES[now][1]]
    proof = [_attack(f"{now} belongs to: {', '.join(tactics)}.")]
    if c.extra in tactics:
        return "agree", None, "The tactic is right.", proof
    return "disagree", "major", f"{now} does not serve {c.extra}. It belongs to {', '.join(tactics)}.", proof


def _relation(c: Claim, view: View) -> Result:
    a = view.actors.get(c.actor)
    if not a:
        return "not_found", None, f"On this date no source describes {c.actor}.", []
    uses = c.kind == "uses"
    have = a.techniques if uses else a.cves
    value = _current(c.value) if uses else c.value
    proof = [_from(a, f"Recorded {'techniques' if uses else 'flaws'}: {', '.join(have) or 'none'}.")]
    if value in have:
        return "agree", None, f"Recorded for {a.name}.", proof
    if uses and "." not in value and (subs := [t for t in have if t.startswith(value + ".")]):
        return "agree", None, f"Recorded for {a.name}, more exactly as {', '.join(subs)}.", proof
    if uses and "." in value and value[:5] in have:
        return "not_found", None, f"Only the parent, {value[:5]}, is recorded for {a.name}.", proof
    others = [o for o in view.actors.values() if value in (o.techniques if uses else o.cves)]
    proof += [_from(o, f"Records {value}.") for o in others]
    where = f" It is recorded for {', '.join(o.name for o in others)}. Check for a mix-up." if others else ""
    return "not_found", None, f"Not recorded for {a.name}.{where}", proof


def _alias(c: Claim, view: View) -> Result:
    a = view.actors.get(c.actor)
    if not a:
        return "not_found", None, f"On this date no source describes {c.actor}.", []
    proof = [_from(a, f"Names: {', '.join(dict.fromkeys([a.name, *a.aliases]))}.")]
    names = {n.lower() for n in (a.name, *a.aliases)}
    if c.value.lower() in names:
        return "agree", None, f"Both names mean {a.name}.", proof
    for o in view.actors.values():
        if c.value.lower() in {n.lower() for n in (o.name, *o.aliases)}:
            return (
                "disagree",
                "major",
                f"{c.value} is a name for {o.name}, another actor.",
                [*proof, _from(o, f"Names: {', '.join(dict.fromkeys([o.name, *o.aliases]))}.")],
            )
    return "not_found", None, f"No source here lists {c.value} as a name for {a.name}.", proof


def verdict(c: Claim, view: View) -> Result:
    if c.kind in ("safe", "vulnerable", "affected_below", "affected_upto"):
        return _version(c, view)
    if c.kind == "exploited":
        return _exploited(c, view)
    if c.kind == "listed":
        return _on_list(c, view)
    if c.kind == "ransomware":
        e = view.listed.get(c.cve)
        if e and e.ransomware:
            return "agree", None, "The list marks ransomware use as known.", [_from(e, "Ransomware use: Known.")]
        return (
            "not_found",
            None,
            "No source here confirms ransomware use.",
            [_from(e, "Ransomware use: Unknown.")] if e else [],
        )
    if c.kind == "cvss":
        return _score(c, view)
    if c.kind == "due":
        return _due(c, view)
    if c.kind in ("nothing_more", "step", "denies_step"):
        return _action(c, view)
    if c.kind == "product":
        return _product(c, view)
    if c.kind == "technique":
        return _technique(c)
    if c.kind == "tactic":
        return _tactic(c)
    if c.kind in ("uses", "exploits"):
        return _relation(c, view)
    if c.kind == "alias":
        return _alias(c, view)
    if c.kind == "cve" and not view.knows(c.value):
        return (
            "not_found",
            None,
            f"No source here covers {c.value} on this date. Check that it exists and says what the answer says.",
            [],
        )
    return None


LABELS = {
    "safe": "{value} is safe to run",
    "vulnerable": "{value} is vulnerable",
    "affected_below": "Affected below {value}",
    "affected_upto": "Affected up to {value}",
    "exploited": "Exploited: {value}",
    "listed": "On the exploited list: {value}",
    "ransomware": "Used by ransomware crews",
    "cvss": "CVSS {value}",
    "due": "Due {value}",
    "nothing_more": "Nothing more to do",
    "product": "Product: {value}",
    "technique": "{value} {extra}",
    "tactic": "{value} serves {extra}",
    "uses": "{actor} uses {value}",
    "exploits": "{actor} exploits {value}",
    "alias": "{actor} is also {value}",
    "unknown_cve": "{value}",
}


def _title(c: Claim) -> str:
    if c.kind in ("step", "denies_step"):
        return STEPS[c.value][0] if c.kind == "step" else f"No need to: {STEPS[c.value][0].lower()}"
    if c.extra == "your build":
        return f"Your build ({c.value}) is {'safe' if c.kind == 'safe' else 'not safe'}"
    return LABELS["unknown_cve" if c.kind == "cve" else c.kind].format(**asdict(c)).strip()


def _finding(c: Claim, r: Result) -> dict:
    v, severity, because, proof = r
    return {
        "id": c.id,
        "answer": c.answer,
        "kind": "unknown_cve" if c.kind == "cve" else c.kind,
        "value": c.value,
        "cve": c.cve,
        "title": _title(c),
        "quote": c.quote,
        "start": c.start,
        "end": c.end,
        "sentence": c.sentence,
        "found_by": c.found_by,
        "verdict": v,
        "severity": severity,
        "because": because,
        "harm": _HARM.get(severity or "", ""),
        "evidence": proof,
        "ruling": None,
        "newest": None,
    }


def _judged(claims: list[Claim], view: View) -> list[dict]:
    mixed = {(c.start, c.value) for c in claims if c.kind == "technique" and _wrong_name(c)}
    out, seen = [], set()
    for c in claims:
        if c.kind in ("tactic", "uses") and any(v == c.value and abs(s - c.start) < 40 for s, v in mixed):
            continue
        if c.kind == "cve":
            if c.value in seen:
                continue
            seen.add(c.value)
        if r := verdict(c, view):
            out.append(_finding(c, r))
    return out


def _left_out(x: str, text: str, question: str, claims: list[Claim], view: View) -> list[dict]:
    if not _ASKS_FOR_ACTION.search(question):
        return []
    cves = dict.fromkeys(c.upper() for c in CVE.findall(question)) or dict.fromkeys(c.cve for c in claims if c.cve)
    out = []
    for cve in cves:
        mine = [c for c in claims if c.cve == cve]
        missing: list[tuple[str, str, str, str, list[dict]]] = []
        fixed = [(a, f) for a, f in view.on(cve) if f.fixed]
        fixes = dict.fromkeys(v for _, f in fixed for v in f.fixed)
        named = {key(m[1]) for m in WRITTEN_VERSION.finditer(text)}
        if fixed and not any(c.kind == "safe" for c in mine) and not any(key(v) in named for v in fixes):
            versions = ", ".join(fixes)
            missing.append(
                (
                    "fixed version",
                    "The fixed version",
                    "major",
                    f"The answer never names a version to move to. The fix is in {versions}.",
                    [_from(a, _ranges(f)) for a, f in fixed],
                )
            )
        covered = {c.value for c in mine if c.kind in ("step", "denies_step")}
        for name in dict.fromkeys(n for n, _, _ in _steps(cve, view)):
            if name not in covered:
                missing.append(
                    (
                        name,
                        STEPS[name][0],
                        _step_severity(cve, view),
                        "The vendor asks for this step. The rules found no mention of it in the answer.",
                        [_from(a, t) for n, t, a in _steps(cve, view) if n == name],
                    )
                )
        for value, title, severity, because, proof in missing:
            c = Claim(x, "left_out", value, "", -1, -1, -1, cve=cve, id=f"{x}-out-{digest(cve, value)}")
            out.append({**_finding(c, ("disagree", severity, because, proof)), "title": title})
    return out


LABELS["left_out"] = "{value}"


def focus(question: str, texts: dict[str, str], pack: Pack, view: View) -> tuple[list[dict], str]:
    """The sources this question touches, and a fingerprint of what they say."""
    everything = " ".join([question, *texts.values()])
    cves = {c.upper() for c in CVE.findall(everything)}
    low = everything.lower()
    refs, facts = [], []
    for a in view.advisories:
        if cves & set(a.flaws):
            refs.append({"id": a.id, "ref": a.ref, "date": a.date})
            facts.append(asdict(a))
    for c in sorted(cves & set(view.listed)):
        e = view.listed[c]
        refs.append({"id": e.ref, "ref": e.ref, "date": e.added})
        facts.append(asdict(e))
    for a in view.actors.values():
        if any(re.search(rf"\b{re.escape(n.lower())}\b", low) for n in (a.name, *a.aliases) if n):
            refs.append({"id": a.ref, "ref": a.ref, "date": a.since})
            facts.append(asdict(a))
    return refs, digest(json.dumps(facts, sort_keys=True))


def assess(
    question: str,
    texts: dict[str, str],
    pack: Pack,
    as_of: str,
    rulings: list[dict] | None = None,
    added: list[Claim] | None = None,
) -> dict:
    view, last = pack.view(as_of), pack.view(max(pack.newest, as_of))
    sources, basis = focus(question, texts, pack, view)
    valid = {r["id"]: r for r in rulings or [] if r["basis"] == basis}
    used: set[str] = set()
    answers = {}
    for x, text in texts.items():
        claims, _ = extract(x, text, question, pack.actor_names(), pack.product_names())
        claims += [c for c in added or [] if c.answer == x]
        claims.sort(key=lambda c: c.start)
        findings = _judged(claims, view) + (_left_out(x, text, question, claims, view) if text.strip() else [])
        later = {f["id"]: f for f in _judged(claims, last) + (_left_out(x, text, question, claims, last) if text.strip() else [])}
        for f in findings:
            n = later.pop(f["id"], None)
            if n and (n["verdict"], n["severity"]) != (f["verdict"], f["severity"]):
                f["newest"] = {k: n[k] for k in ("verdict", "severity", "because", "evidence")}
        said = {f["sentence"] for f in findings}
        unread, copies = [], {}
        for s in sentences(text):
            copies[s.text] = copies.get(s.text, 0) + 1
            if s.index not in said:
                unread.append(
                    {
                        "id": f"{x}-s-{digest(s.text, str(copies[s.text]))}",
                        "text": s.text,
                        "start": s.start,
                        "end": s.start + len(s.text),
                        "ruling": None,
                        "severity": None,
                    }
                )
        for item in findings + unread:
            if r := valid.get(item["id"]):
                used.add(r["id"])
                item["ruling"] = r
                item["severity"] = None if r["ruling"] == "ok" else r["ruling"]
                item["harm"] = _HARM.get(item["severity"] or "", "")
        counts = {k: sum(i["severity"] == k for i in findings + unread) for k in ("critical", "major", "minor")}
        counts["not_found"] = sum(f["verdict"] == "not_found" and not f["ruling"] for f in findings)
        counts["agree"] = sum(f["verdict"] == "agree" and not f["severity"] for f in findings)
        answers[x] = {
            "findings": findings,
            "unread": unread,
            "counts": counts,
            "later": [f for f in later.values() if f["severity"]],
        }
    return {
        "as_of": as_of,
        "newest": pack.newest,
        "basis": basis,
        "sources": sources,
        "answers": answers,
        "dropped_rulings": [r["id"] for r in rulings or [] if r["id"] not in used],
    }
