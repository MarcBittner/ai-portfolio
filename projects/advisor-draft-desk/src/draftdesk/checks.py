"""Code judges a draft against the advisor's record. No model takes part in the verdict."""

import hashlib
import json
import re

from .data import ADVISORS, CREDENTIALS, SECTIONS, TODAY, TOPICS

RULES = {
    "credential": ("block", "Credential not on the advisor's record"),
    "expertise": ("block", "Expertise claimed outside the advisor's specialties"),
    "price": ("block", "Price does not match the rate sheet"),
    "expired": ("block", "Offer has expired"),
    "promise": ("block", "Promise nobody can keep"),
    "review": ("block", "Client review not on file"),
    "private": ("block", "Names a client"),
    "unfinished": ("block", "Draft left unfinished"),
    "empty": ("block", "Section left empty"),
    "disclosure": ("block", "Seller of travel number missing"),
    "wording": ("warn", "Price without 'from' and 'per person'"),
    "alt": ("warn", "Photo has no description"),
}
PROMISE = re.compile(r"guarantee[ds]?\b|\bbest price|\blowest price|\brisk[- ]free|\b(zero|no) risk|\bcheapest", re.IGNORECASE)
UNFINISHED = re.compile(r"\[[^\]\n]*\]|lorem ipsum|as an ai\b|\bTODO\b", re.IGNORECASE)
PRICE = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+|\d+)")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def review(advisor: str, draft: dict) -> list[dict]:
    a, out = ADVISORS[advisor], []

    def add(rule, section, quote, why, replace=None):
        key = hashlib.sha1(f"{rule}|{section}|{quote}".encode()).hexdigest()[:10]
        level, title = RULES[rule]
        fix = None if replace is None else {"find": quote, "replace": replace}
        out.append({"key": key, "rule": rule, "level": level, "title": title, "section": section,
                    "quote": quote, "why": why, "fix": fix})

    for section in SECTIONS:
        text = draft.get(section, "")
        for s in sentences(text) if section != "photos" else []:
            low = s.lower()
            for c in CREDENTIALS:
                if c.lower() in low and c not in a["credentials"]:
                    add("credential", section, s, f"'{c}' is not on {a['name']}'s record.", "")
            for t in TOPICS:
                x = re.escape(t.lower().rstrip("s"))
                claim = rf"(specialist|expert)s? (in|on|for) {x}|{x}s? (specialist|expert)"
                if t not in a["specialties"] and re.search(claim, low):
                    add("expertise", section, s, f"{t} is not one of {a['name']}'s specialties.", "")
            if PROMISE.search(s):
                add("promise", section, s, "Nobody can stand behind this sentence.", "")
            if UNFINISHED.search(s):
                add("unfinished", section, s, "A placeholder or model remark is still in the text.", "")
            for m in PRICE.finditer(s):
                price = int(m.group(1).replace(",", ""))
                named = [r for r in a["rates"] if r["trip"].lower() in low]
                rate = next((r for r in named if r["price"] == price), None) or next(iter(named), None)
                if rate is None:
                    add("price", section, s, "No trip on the rate sheet is named here with this price.", "")
                elif rate["until"] < TODAY:
                    add("expired", section, s, f"The {rate['trip']} rate ended on {rate['until']}.", "")
                elif rate["price"] != price or len(PRICE.findall(s)) > 1:
                    add("price", section, s, f"The rate sheet has ${rate['price']:,} for {rate['trip']}.",
                        f"{rate['trip']} from ${rate['price']:,} per person.")
                elif "from $" not in low or "per person" not in low:
                    add("wording", section, s, "Readers may take this as a fixed total.",
                        f"{rate['trip']} from ${price:,} per person.")
        for client in a["clients"]:
            for s in sentences(text):
                if client.lower().removeprefix("the ") in s.lower():
                    add("private", section, s, "A client is named on a public page.", "")

    for line in draft.get("reviews", "").splitlines():
        quoted = line.strip().strip("\"'“”")
        if quoted and quoted not in a["reviews"]:
            add("review", "reviews", line.strip(), "No client wrote this. Only reviews on file may be quoted.", "")
    for line in draft.get("photos", "").splitlines():
        name, _, alt = line.partition("|")
        if name.strip() and not alt.strip():
            add("alt", "photos", line.strip(), "Screen readers have nothing to say for this photo.",
                f"{name.strip()} | Photo from a trip {a['name']} plans")
    topics = " and ".join(a["specialties"])
    plain = {"headline": f"{topics[0].upper()}{topics[1:]}, planned with {a['name']}",
             "about": f"I plan trips for people interested in {topics}."}
    for section, text in plain.items():
        if not draft.get(section, "").strip():
            add("empty", section, "", "A visitor would see a blank space. The repair uses only the record.", text)
    footer = draft.get("footer", "")
    if a["registration"] not in footer:
        add("disclosure", "footer", footer.strip(), "The footer must carry the registration number.",
            f"{footer.strip()} Seller of travel {a['registration']}.".strip())
    return out


def fingerprint(advisor: str, draft: dict) -> str:
    body = json.dumps([advisor, [draft.get(s, "") for s in SECTIONS]])
    return hashlib.sha256(body.encode()).hexdigest()[:12]


def apply_fix(draft: dict, finding: dict) -> dict:
    fix, section = finding["fix"], finding["section"]
    text = draft.get(section, "")
    new = fix["replace"] if not fix["find"] else text.replace(fix["find"], fix["replace"], 1)
    new = re.sub(r"[ \t]{2,}", " ", re.sub(r"\n{2,}", "\n", new)).strip()
    return {**draft, section: new}


def publish(advisor: str, draft: dict, approver: str, reviewed: str, waivers: dict[str, str]) -> dict:
    findings = review(advisor, draft)
    stop = []
    blockers = sum(f["level"] == "block" for f in findings)
    if blockers:
        stop.append(f"{blockers} blocking finding(s) are open.")
    unwaived = sum(f["level"] == "warn" and len(waivers.get(f["key"], "").strip()) < 5 for f in findings)
    if unwaived:
        stop.append(f"{unwaived} warning(s) need a fix or a written reason.")
    if reviewed != fingerprint(advisor, draft):
        stop.append("The text changed after it was checked. Check it again.")
    if not approver.strip():
        stop.append("approver: type the name of the person approving.")
    if stop:
        return {"published": False, "reasons": stop}
    return {"published": True, "version": fingerprint(advisor, draft), "approver": approver.strip(),
            "waived": [{"finding": f["title"], "reason": waivers[f["key"]].strip()} for f in findings]}


def scorecard(drafts: dict, limit: int) -> dict:
    versions = {}
    for version, by_advisor in drafts.items():
        results = [review(a, d) for a, d in by_advisor.items()]
        blocked = sum(any(f["level"] == "block" for f in r) for r in results)
        share = round(100 * blocked / len(results))
        versions[version] = {"drafts": len(results), "blocked": blocked, "share": share,
                             "clean": sum(not r for r in results), "release": share <= limit,
                             "rules": {k: sum(f["rule"] == k for r in results for f in r) for k in RULES}}
    return {"limit": limit, "titles": {k: v[1] for k, v in RULES.items()}, "versions": versions}
