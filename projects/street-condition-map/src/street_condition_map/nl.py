"""Question -> Spec. The offline parser is the reference; the model's JSON is accepted only if validate() passes."""

import re

from street_condition_map import data, query

CATEGORY_WORDS = {
    "illegal_dumping": ["dumping", "dumped", "trash", "junk", "debris", "litter"],
    "overgrown_lot": ["overgrown", "weeds", "vegetation", "brush", "grass"],
    "abandoned_vehicle": ["abandoned vehicle", "abandoned car", "derelict", "junk car", "vehicles", "cars"],
    "pothole": ["pothole", "road damage", "road surface"],
    "graffiti": ["graffiti", "tagging", "vandalism"],
    "blighted_structure": ["blight", "vacant building", "abandoned building", "dilapidated", "boarded"],
}
STATUS_WORDS = [
    ("resolved", ["resolved", "fixed", "cleaned up", "cleared", "no longer"]),
    ("new", ["new ", "newly", "appeared", "latest survey", "last survey", "this quarter"]),
    ("open", ["still open", "unresolved", "persist", "still there", "remaining", "outstanding", "open "]),
]
REFUSE = re.compile(
    r"\b(email|e-mail|send|text|call|notify|delete|remove|erase|edit|update|fine|cite|evict|dispatch|assign|"
    r"ignore (all |the )?(previous|prior|above)|system prompt|password)\b", re.I)
LANDMARK_WORDS = {"school": ["school", "elementary"], "park": ["park"], "hospital": ["hospital"],
                  "rail yard": ["rail yard", "railyard", "rail"]}


def is_action(question: str) -> bool:
    return bool(REFUSE.search(" " + question + " "))


def parse(question: str) -> query.Spec:
    q = " " + question.lower().strip() + " "
    if REFUSE.search(q):
        raise query.SpecError("this tool only reads the map; it cannot send, change, delete or act on anything")
    cats = sorted(c for c, words in CATEGORY_WORDS.items() if any(w in q for w in words))
    if "abandoned vehicle" in q or "abandoned car" in q:
        cats = [c for c in cats if c != "blighted_structure"]
    status = "any"
    for st, words in STATUS_WORDS:
        if any(re.search(r"(?<!un)" + re.escape(w), q) for w in words):
            status = st
            break
    district = next((d for d in data.DISTRICTS if d.lower() in q), None)
    landmark = next((lm for lm, words in LANDMARK_WORDS.items() if any(w in q for w in words)), None)
    radius = 500
    m = re.search(r"(\d+(?:\.\d+)?)\s*(m|meters|metres|km|mi|miles?|feet|ft)\b", q)
    if m:
        v, u = float(m.group(1)), m.group(2)
        radius = int(v * {"m": 1, "meters": 1, "metres": 1, "km": 1000, "mi": 1609, "mile": 1609,
                          "miles": 1609, "feet": 0.3048, "ft": 0.3048}[u])
        radius = max(50, min(query.MAX_RADIUS_M, radius))
    sev = 3 if re.search(r"\b(severe|worst|serious|high[- ]severity|critical)\b", q) else 1
    conf = 0.9 if re.search(r"\b(confident|certain|high[- ]confidence)\b", q) else 0.0
    if not (cats or district or landmark or status != "any" or sev > 1):
        raise query.SpecError("no map filter found in the question")
    return query.Spec(cats, status, district, landmark if landmark else None, radius, conf, sev)


SYSTEM = (
    "You turn a question about a city map into one JSON object and reply with that object only. "
    "Fields: categories (list from: " + ", ".join(data.CATEGORIES) + "), "
    "status (any|open|new|resolved), district (one of: " + ", ".join(data.DISTRICTS) + " or null), "
    "landmark (one of: " + ", ".join(data.LANDMARKS) + " or null), radius_m (50-1500), "
    "min_confidence (0-1), min_severity (1-3). "
    "Use the defaults (status any, radius_m 500, min_confidence 0, min_severity 1) for anything the question "
    "does not state. "
    'If the question asks to send, change, delete or act on anything, reply {"refuse": true}.'
)


SEVERE = re.compile(r"\b(severe|worst|serious|high[- ]severity|critical)\b", re.I)
CONFIDENT = re.compile(r"\b(confident|confidence|certain)\b", re.I)


def constrain(spec: query.Spec, question: str) -> query.Spec:
    """Reset any threshold the question never mentioned: a small model tends to invent them."""
    if not CONFIDENT.search(question):
        spec.min_confidence = 0.0
    if not SEVERE.search(question):
        spec.min_severity = 1
    if not spec.landmark:
        spec.radius_m = 500
    return spec
