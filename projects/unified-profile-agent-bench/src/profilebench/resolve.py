"""Identity resolution: match rules link source records; linked records form one unified individual."""
import re
from itertools import combinations

from .data import RECORDS

FIELDS = ("id", "stream", "person", "first", "last", "email", "phone", "postal")


def records() -> list[dict]:
    return [dict(zip(FIELDS, r, strict=True)) for r in RECORDS]


def email(v: str) -> str:
    return v.strip().lower()


def phone(v: str) -> str:
    digits = re.sub(r"\D", "", v)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return f"+1{digits}" if len(digits) == 10 else ""


def within_one_edit(a: str, b: str) -> bool:
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + (len(a) >= len(b)):] == b[i + (len(b) >= len(a)):]


def first_names_agree(a: str, b: str) -> bool:
    a, b = a.lower().rstrip("."), b.lower().rstrip(".")
    return a.startswith(b) or b.startswith(a)


RULES = {
    "email_name": ("Normalised email and first name", lambda a, b: bool(email(a["email"])) and email(a["email"]) == email(b["email"])
                   and first_names_agree(a["first"], b["first"])),
    "phone_name": ("Phone and first name", lambda a, b: bool(phone(a["phone"])) and phone(a["phone"]) == phone(b["phone"])
                   and first_names_agree(a["first"], b["first"])),
    "fuzzy_name_postal": ("Fuzzy last name, first name and postal code",
                          lambda a, b: a["postal"] == b["postal"] and first_names_agree(a["first"], b["first"])
                          and within_one_edit(a["last"].lower(), b["last"].lower())),
    "email_only": ("Email address alone", lambda a, b: bool(email(a["email"])) and email(a["email"]) == email(b["email"])),
    "phone_only": ("Phone number alone", lambda a, b: bool(phone(a["phone"])) and phone(a["phone"]) == phone(b["phone"])),
    "household": ("Same last name and postal code (household)",
                             lambda a, b: a["postal"] == b["postal"] and a["last"].lower() == b["last"].lower()),
}
DEFAULT_RULES = ["email_name", "phone_name"]


def resolve(active: list[str]) -> list[dict]:
    recs = records()
    parent = {r["id"]: r["id"] for r in recs}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    links = []
    for a, b in combinations(recs, 2):
        hit = [k for k in active if RULES[k][1](a, b)]
        if hit:
            links.append((a["id"], b["id"], hit[0]))
            parent[find(b["id"])] = find(a["id"])
    groups: dict[str, list[dict]] = {}
    for r in recs:
        groups.setdefault(find(r["id"]), []).append(r)
    out = []
    for n, members in enumerate(groups.values(), 1):
        ids = {m["id"] for m in members}
        out.append({
            "id": f"UI-{n:02d}",
            "name": max((f"{m['first']} {m['last']}" for m in members), key=len),
            "records": [{k: m[k] for k in FIELDS if k != "person"} for m in members],
            "phones": sorted({phone(m["phone"]) for m in members} - {""}),
            "rules": sorted({RULES[k][0] for a, _, k in links if a in ids}),
            "mixed": len({m["person"] for m in members}) > 1,
        })
    return out


def score(profiles: list[dict]) -> dict:
    truth = {r["id"]: r["person"] for r in records()}
    cluster = {r["id"]: p["id"] for p in profiles for r in p["records"]}
    tp = fp = fn = 0
    for a, b in combinations(truth, 2):
        same, linked = truth[a] == truth[b], cluster[a] == cluster[b]
        tp += same and linked
        fp += linked and not same
        fn += same and not linked
    return {
        "source_records": len(truth),
        "unified_profiles": len(profiles),
        "consolidation_rate": round(1 - len(profiles) / len(truth), 2),
        "precision": round(tp / (tp + fp), 2) if tp + fp else 1.0,
        "recall": round(tp / (tp + fn), 2) if tp + fn else 1.0,
        "mixed_profiles": sum(p["mixed"] for p in profiles),
    }
