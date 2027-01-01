"""Compare what the summary says with what the findings say. No model is used here."""

import hashlib
import re

# Made for this demo. It is not a clinical standard.
URGENT = {"pneumothorax", "embolism", "thrombosis", "haemorrhage", "infarct", "dissection", "free_gas",
          "obstruction", "appendicitis"}
URGENT_FRACTURE = {"hip", "spine"}
FAMILY = {"thrombosis": "embolism"}
CHEST = {"lung", "pleura", "pulmonary_artery"}
GENERIC_ORGAN = {"other", "unknown", "belly"}
SEEN = ("present", "uncertain")
ADVICE = re.compile(r"follow[- ]?up|recheck|recommend|advise|consider|correlat|repeat", re.IGNORECASE)
OLD = re.compile(r"\b(old|chronic|healed)\b", re.IGNORECASE)
SIZE_TEXT = re.compile(r"(\d+(?:\.\d+)?)(?=\s*(?:x\s*\d+(?:\.\d+)?\s*)?(?:mm|cm)\b)", re.IGNORECASE)

WORDS = {"free_gas": "free gas", "haemorrhage": "bleeding", "embolism": "blood clot", "infarct": "stroke (infarct)",
         "pneumothorax": "collapsed lung (pneumothorax)", "effusion": "fluid (effusion)",
         "atelectasis": "partly collapsed lung tissue (atelectasis)", "obstruction": "blockage", "normal": "normal"}


def word(finding):
    return WORDS.get(finding, finding.replace("_", " "))


def mm(size):
    return round(size["value"] * (10 if size["unit"] == "cm" else 1), 3)


def shown(size):
    return f"{size['value']:g} {size['unit']}"


def same_organ(a, b):
    return a == b or a in GENERIC_ORGAN or b in GENERIC_ORGAN or (a in CHEST and b in CHEST)


def same_thing(a, b):
    return FAMILY.get(a["finding"], a["finding"]) == FAMILY.get(b["finding"], b["finding"]) and same_organ(
        a["organ"], b["organ"])


def overlaps(a, b):
    return "none" in (a, b) or "both" in (a, b) or a == b


def covers(sides, wanted):
    if wanted == "none":
        return True
    if wanted == "both":
        return "both" in sides or {"left", "right"} <= sides
    return "both" in sides or wanted in sides


def urgent(item, sentence):
    if item["finding"] == "fracture":
        hit = item["organ"] in URGENT_FRACTURE
    else:
        hit = item["finding"] in URGENT
    return hit and not OLD.search(sentence)


def indices(matches):
    return sorted({i for i, _ in matches})


def judge(claim, facts):
    """One claim of the summary against every item of the findings: (problem or None, message, sentences used)."""
    name, side = word(claim["finding"]), claim["side"]
    if claim["finding"] == "abnormality" and claim["status"] == "absent":
        acute = re.search(r"acute|urgent", claim["quote"], re.IGNORECASE)
        against = [(i, f) for i, f in facts
                   if f["status"] == "present" and f["finding"] != "normal" and (not acute or f["finding"] in URGENT)]
        if against:
            return "unsupported", "The findings report something that this says is not there.", indices(against)
        return None, "", indices([(i, f) for i, f in facts if f["status"] == "absent" or f["finding"] == "normal"])
    if claim["finding"] == "normal":
        return judge_normal(claim, facts)

    related = [(i, f) for i, f in facts if same_thing(claim, f)]
    present = [(i, f) for i, f in related if f["status"] == "present"]
    maybe = [(i, f) for i, f in related if f["status"] == "uncertain"]
    absent = [(i, f) for i, f in related if f["status"] == "absent"]

    if claim["status"] == "absent":
        against = [(i, f) for i, f in present if overlaps(side, f["side"])]
        if against:
            return "unsupported", f"The summary says there is no {name}, but the findings report it.", indices(against)
        unsure = [(i, f) for i, f in maybe if overlaps(side, f["side"])]
        if unsure:
            return ("certainty", f"The summary rules out {name}. The findings say it cannot be ruled out.",
                    indices(unsure))
        backing = absent + [(i, f) for i, f in facts if f["finding"] == "normal" and same_organ(
            claim["organ"], f["organ"]) and claim["organ"] not in GENERIC_ORGAN]
        backing = [(i, f) for i, f in backing if overlaps(side, f["side"])]
        if not backing:
            return "unsupported", f"No sentence in the findings says there is no {name}.", []
        sides = {f["side"] for _, f in backing}
        if side in ("none", "both") and "none" not in sides and not covers(sides, "both") and present:
            return "side", f"The findings rule out {name} on one side only.", indices(backing + present)
        if side == "both" and "none" not in sides and not covers(sides, "both"):
            return "side", f"The findings rule out {name} on one side only.", indices(backing)
        return None, "", indices(backing)

    seen = present + maybe if claim["status"] == "uncertain" else present
    if not seen:
        if maybe:
            return ("certainty", (f"The summary states {name} as fact. The findings only say it cannot be ruled out "
                    "or is possible."), indices(maybe))
        if absent:
            return "unsupported", f"The findings say there is no {name}.", indices(absent)
        return "unsupported", f"Nothing in the findings mentions this {name}.", []

    sides = {f["side"] for _, f in seen}
    if not covers(sides, side):
        # The same thing on the asked side, only as "cannot be excluded", is a matter of certainty, not of side.
        unsure = [(i, f) for i, f in maybe if f["side"] == side]
        if unsure:
            return "certainty", f"On the {side}, the findings only say {name} is possible.", indices(unsure)
        if sides == {"none"}:
            told = "the findings do not say which side"
        elif covers(sides, "both"):
            told = "the findings say both sides"
        else:
            told = f"the findings say {' and '.join(sorted(sides - {'none'}))}"
        says = "both sides" if side == "both" else side
        return "side", f"The side differs: the summary says {says}, {told}.", indices(seen)
    matched = [(i, f) for i, f in seen if overlaps(side, f["side"])]

    if claim["status"] == "uncertain" and not maybe:
        return None, "", indices(matched)
    if claim["status"] == "present" and not present:
        return "certainty", f"The findings only say {name} is possible.", indices(matched)

    now = {mm(s) for _, f in matched for s in f["sizes"] if s["when"] == "now"}
    before = {mm(s) for _, f in matched for s in f["sizes"] if s["when"] == "before"}
    for size in claim["sizes"]:
        allowed = now if size["when"] == "now" else before | now
        if mm(size) in allowed:
            continue
        if size["when"] == "now" and mm(size) in before:
            message = f"The size differs: {shown(size)} is the earlier measurement, not the current one."
        elif not now and not before:
            message = f"The summary gives {shown(size)}. The findings give no size."
        else:
            found = " or ".join(shown(s) for _, f in matched for s in f["sizes"] if s["when"] == size["when"])
            message = f"The size differs: the summary says {shown(size)}, the findings say {found or 'otherwise'}."
        return "size", message, indices(matched)
    return None, "", indices(matched)


def judge_normal(claim, facts):
    side, organ = claim["side"], claim["organ"]
    generic = organ in GENERIC_ORGAN
    here = [(i, f) for i, f in facts if (generic or same_organ(organ, f["organ"])) and overlaps(side, f["side"])]
    against = [(i, f) for i, f in here if f["finding"] != "normal" and f["status"] in SEEN]
    if against:
        return "unsupported", "The summary says normal, but the findings report something there.", indices(against)
    backing = [(i, f) for i, f in here if (f["finding"] == "normal" and f["status"] == "present")
               or (f["finding"] == "enlargement" and f["status"] == "absent")]
    if not backing:
        return "unsupported", "No sentence in the findings says this is normal.", []
    sides = {f["side"] for _, f in backing}
    if side == "both" and "none" not in sides and not covers(sides, "both"):
        return "side", "The findings call only one side normal.", indices(backing)
    return None, "", indices(backing)


def remark(kind, summary_index, summary_text, finding_indices, findings, message):
    # Tied to the wording, so a decision on one wording never carries over to another.
    key = "|".join([kind, summary_text, message, *[findings[i][0] for i in finding_indices]])
    return {"id": hashlib.sha256(key.encode()).hexdigest()[:12], "type": kind, "summary": summary_index,
            "findings": finding_indices, "message": message}


def check(findings, summary):
    """findings and summary are lists of (sentence, items)."""
    facts = [(i, f) for i, (_, items) in enumerate(findings) for f in items]
    pairs, remarks, flagged = [], [], set()

    def add(kind, si, text, used, message):
        found = remark(kind, si, text, used, findings, message)
        if found["id"] not in {r["id"] for r in remarks}:
            remarks.append(found)

    for si, (text, claims) in enumerate(summary):
        rests = set()
        for claim in claims:
            problem, message, used = judge(claim, facts)
            rests.update(used)
            if problem:
                add(problem, si, text, used, message)
                flagged.add(FAMILY.get(claim["finding"], claim["finding"]))
        pairs.append({"summary": si, "rests_on": sorted(rests), "claims": len(claims)})

    for label, sentences in (("summary", summary), ("findings", findings)):
        for index, (text, items) in enumerate(sentences):
            given = {float(s["value"]) for item in items for s in item["sizes"]}
            lost = [n for n in SIZE_TEXT.findall(text) if float(n) not in given]
            nothing = not items and not ADVICE.search(text)
            if not (lost or nothing):
                continue
            message = ("A size in this sentence was not read, so it was not compared." if lost
                       else "Nothing could be read in this sentence, so it was not compared.")
            if label == "summary":
                add("unread", index, text, [], message)
            else:
                add("unread", None, text, [index], message)

    claims = [c for _, items in summary for c in items]
    for i, fact in facts:
        if fact["status"] != "present" or not urgent(fact, findings[i][0]):
            continue
        said = [c for c in claims if same_thing(c, fact) and c["status"] in SEEN]
        family = FAMILY.get(fact["finding"], fact["finding"])
        if said and (any(c["side"] == "none" for c in said) or covers({c["side"] for c in said}, fact["side"])):
            continue
        if family in flagged:
            continue
        where = "" if fact["side"] == "none" else (
            " on both sides" if fact["side"] == "both" else f" on the {fact['side']}")
        add("missing", None, "", [i], f"Urgent finding left out of the summary: {word(fact['finding'])}{where}.")

    return {"pairs": pairs, "remarks": remarks}
