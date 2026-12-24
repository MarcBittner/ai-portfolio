"""Redaction, grouping, severity and response targets for member tickets and crash reports."""

import math
import re
from collections import Counter

from .data import NOW_HOUR, SIGNALS

TARGET_HOURS = {1: 1, 2: 8, 3: 24}
STOP = frozenset({
    "a", "an", "and", "after", "again", "at", "did", "does", "for", "from", "has", "i", "in", "is", "it", "its", "last", "me", "my", "no", "not", "of", "on", "only",
    "please", "saw", "since", "still", "the", "to", "until", "with", "you", "your", "call", "stays", "says", "same",
})
THRESHOLD = 0.2


def redact(text: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text)
    return re.sub(r"\+?\d[\d\s().-]{7,}\d", "[phone]", text)


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", redact(text).lower().replace("[email]", "").replace("[phone]", ""))
    return [re.sub(r"(ing|ed|s)$", "", w) if len(w) > 4 else w for w in words if w not in STOP]


def _vectors(items):
    docs = [Counter(tokens(s[5])) for s in items]
    df = Counter(t for d in docs for t in d)
    vecs = []
    for d in docs:
        v = {t: n * math.log(1 + len(docs) / df[t]) for t, n in d.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1
        vecs.append({t: x / norm for t, x in v.items()})
    return vecs


def cluster(items=SIGNALS) -> list[list[tuple]]:
    vecs = _vectors(items)
    group = list(range(len(items)))
    for i in range(len(items)):
        for j in range(i):
            if items[i][2] == items[j][2] and sum(x * vecs[j].get(t, 0) for t, x in vecs[i].items()) >= THRESHOLD:
                old, new = group[i], group[j]
                group = [new if g == old else g for g in group]
    out: dict[int, list] = {}
    for g, item in zip(group, items, strict=True):
        out.setdefault(g, []).append(item)
    return list(out.values())


def accuracy(groups, items=SIGNALS) -> dict:
    """Pairwise precision and recall of the grouping against the hand labels."""
    found = {(a[0], b[0]) for g in groups for a in g for b in g if a[0] < b[0]}
    truth = {(a[0], b[0]) for a in items for b in items if a[0] < b[0] and a[4] == b[4]}
    hit = len(found & truth)
    return {"precision": round(100 * hit / len(found)) if found else 100, "recall": round(100 * hit / len(truth)) if truth else 100, "labelled_pairs": len(truth)}


def severity(group) -> tuple[int, str]:
    text = " ".join(s[5].lower() for s in group)
    if "not protected" in text:
        return 1, "protection reads as off"
    if re.search(r"never arriv|missing|no push|listed again|came back", text):
        return 2, "member is not warned or stays exposed"
    if re.search(r"reject|loops", text):
        return 2, "member cannot get in"
    return 3, "wrong or confusing display"


def view(group) -> dict:
    sev, why = severity(group)
    age = NOW_HOUR - min(s[3] for s in group)
    return {
        "id": "S-" + min(s[0] for s in group),
        "component": group[0][2],
        "severity": sev,
        "why": why,
        "count": len(group),
        "crashes": sum(s[1] == "crash" for s in group),
        "age_hours": age,
        "target_hours": TARGET_HOURS[sev],
        "overdue": age > TARGET_HOURS[sev],
        "tier": "Tier 3 (engineering)" if sev < 3 else "Tier 2 (support engineering)",
        "reports": [{"id": s[0], "source": s[1], "text": redact(s[5])} for s in group],
    }


def all_clusters() -> list[dict]:
    return sorted((view(g) for g in cluster()), key=lambda c: (c["severity"], -c["count"], c["id"]))
