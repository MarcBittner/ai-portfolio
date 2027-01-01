"""Finds reports a doctor makes in passing: side effects, quality complaints, special situations.

The rules lean towards flagging. A person reads each flag; a missed report is the costlier mistake.
"""
import re
from datetime import datetime, timedelta

from . import library

EVENT = (r"diarrh?o?ea|vomit\w*|nausea|nauseous|rash\w*|jaundic\w*|breathless\w*|dyspnoea|dyspnea|short(ness)? of breath|cough\w*|"
         r"fever|pyrexia|pneumonitis|interstitial lung disease|ild|faint\w*|syncope|collapse[ds]?|dizz\w+|seizures?|"
         r"convulsions?|headaches?|migraine|bleed\w*|bled|haemorrhag\w*|hemorrhag\w*|bruis\w*|thrombos\w+|embolism|stroke|"
         r"heart attack|infarction|arrhythmia|palpitations?|qt prolong\w*|chest pain|abdominal pain|stomach pain|pain|"
         r"swelling|swollen|oedema|edema|anaphyla\w+|allergic reaction|hives|itch\w*|infection|sepsis|neutropenia|"
         r"an(a)?emia|hepatitis|liver failure|kidney failure|renal failure|raised (liver enzymes|alt|ast)|hypokala?emia|"
         r"dehydrat\w+|fatigue|weakness|confus\w+|hallucinat\w+|depress\w+|insomnia|mouth sores?|stomatitis|hair loss|"
         r"blisters on|burning|numb\w*|blurr(ed|y) vision|sees double|double vision|fell|falls?|dies?|died|death|lost (her|his|their) (hearing|sight|vision|hair|appetite|consciousness)|(hearing|weight) loss|"
         r"lost \d+ ?(kg|lbs?|pounds)|elevated \w+|(platelets?|ha?emoglobin|hb|neutrophils?|blood pressure|heart rate) (dropped|fell|rose|went)|"
         r"went to (the )?(er|a&e|emergency)|tachycardia|bradycardia|tremors?|ulcers?|(alt|ast|bilirubin|creatinine|lipase) (is|was|of|at|rose|went)|"
         r"side effects?|adverse (event|reaction)s?|toxicity|"
         r"miscarr\w+|passed away|mela?ena|transaminitis|stillb\w+|constipat\w+|hypertension|hypotension|cramps?|unwell|sick")
HAPPENED = (r"had|has|have|having|developed|develops|experienced|experiencing|got|gets|getting|presented|admitted|reported|"
            r"reports|suffered|suffers|with|after|from|complain\w*|showed|shows|is|was|were|noticed|new|started|now|felt|feels")
EVENT_VERB = r"sees double|lost .*|die|(alt|ast|bilirubin|creatinine|lipase) .*|passed away|vomited|fainted|collapsed|bled|fell|died|miscarried"
PATIENT = (r"\b(my|our|his|her) (\S+ ){0,3}?(patients?|mother|father|wife|husband|son|daughter|child)\b|"
           r"\b(his|her) (tumou?r|cancer|kidneys?|liver|heart|lungs?|skin|blood|hands?|feet)\b|\b(my|our) (\S+ )?(lady|man|woman|gentleman)\b|\bpatients? of (mine|ours)\b|\bone of (my|our) patients\b|\b\d{1,3}[- ]years?[- ]old\b|\b\d{1,3} ?(yo|y/o)\b|"
           r"(?<!if )\b(one|the|this|that|another) (\S+ ){0,2}?patient\b|"
           r"\b(we|i) (have|had|saw|see|treat|am treating|are treating) an? (\S+ ){0,2}?(patient|man|woman|lady|gentleman|boy|girl)\b|"
           r"\b(s?he) (has|had|is|was|developed|got|took|takes|passed|vomited|fainted|fell|died|felt|feels|reports|reported|complain\w*|started|stopped|went|lost|came)\b|"
           r"\b(the|this) patient (has|had|is|was|developed|got|took|vomited|fainted|fell|died|reports|reported)\b|"
           r"(?<![\w] )\b(patient|pt)\b(?= (on|with|had|has|is|was|became|lost|developed|came|took|complain\w*|reports|reported|presented|presents|\d))|\bpt\b|"
           r"\bhad a patient\b|(?<!how many )(?<!in how many )\b(two|three|four|five|several|some|\d+)( of (my|our))? patients\b(?! did)|"
           r"\ba (nurse|colleague|child|relative|carer|caregiver) (swallowed|took|had|got|inhaled)\b")
# A patient who "came in with" something is a report even when the word list does not know the symptom.
UNLISTED = (r"\b(came in with|presented with|presents with|admitted with|developed|complain(s|ed|ing) of|suffer(s|ed|ing) from|"
            r"because of|due to)\b(?!\W+(the|a|an)?\W*(food|interaction|age|weight|cancer|progression)\b)\W+\w+")
GENERAL = (r"\bhow (often|common|frequent|likely|many)\b|\bwhat is the (rate|risk|incidence)\b|\bincidence\b|\brisk of\b|"
           r"\bif (a|an|the|my|our|she|he|they|any)\b|\bin case\b|\bwhat if\b|\b(can|does|could|may|might) \S+ (cause|lead)\b|"
           r"\bprevent\b|\bhistory of\b")
NEGATED = r"\b(no|not|without|denies|denied|never|free of|neither|nor)\b(\W+\w+){0,3}\W*$"
PACK = r"tablets?|blisters?|bottles?|packs?|packets?|box(es)?|capsules?|seals?|leaflets?|labels?|cartons?|vials?"
FAULT = (r"cracked|broken|discolou?red|damaged|chipped|crushed|crumbl\w+|leak\w*|missing|empty|torn|mould\w*|moldy|smell\w*|"
         r"counterfeit|fake|wrong (strength|label|tablets?|colou?r|count)|foreign (matter|body|particle)|"
         r"stuck together|sticky|already open\w*|only \d+ tablets instead of|different (colou?r|shape|size|look)")
SPECIAL = {
    "Exposure in pregnancy or breastfeeding": r"\bpregnant\b|\bin (her|the) (first|second|third) trimester\b|\bbreastfeeding\b",
    "Overdose or medication error": (r"\boverdos\w*|\bdouble dose\b|\btook (two|three|too many|too much|twice)\b|"
                                     r"\bby mistake\b|\bwrong dose\b|\b(took|taken|taking|given|swallowed) \d+ ?mg instead of\b|\b(son|daughter|child|toddler) (swallowed|took|ate)\b|\baccidental\w*|\bby accident\b"),
    "Lack of effect": (r"\b(did|does|do) not work\b|\bdidn'?t work\b|\bnot working\b|\bstopped working\b|\b(no|lack of) effect\b|"
                      r"\b(tumou?r|cancer|disease) (has |have )?(progressed|grew|grown)\b"),
}
SERIOUS = (r"\badmitted\b|\bhospitali[sz]\w+|\b(taken to|in) (the )?hospital\b|\bintensive care\b|\bicu\b|\blife[- ]threatening\b|"
           r"\bdied\b|\bdeath\b|\bfatal\b|\bemergency (room|department)\b|\bwent to (the )?(er|a&e|emergency)\b|\bbirth defect\b|\bpermanent\w* (damage|disab\w+)")
BATCH = r"\b(batch|lot)\W+(no\.?|number)?\W*[A-Z]*\d\w*"
PRODUCT = rf"\b({library.PRODUCT}|{library.SUBSTANCE})\b"

LABELS = {"adverse_event": "Side effect", "quality_complaint": "Quality complaint",
          "special_situation": "Special situation"}
DESKS = {"adverse_event": "drug safety", "special_situation": "drug safety", "quality_complaint": "quality"}
LIMITS = {"business_day": "1 business day", "24h": "24 hours"}


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'“])|\n+", text.strip())
    return [p.strip() for p in parts if p and p.strip()]


def _has(pattern: str, text: str) -> re.Match | None:
    return re.search(pattern, text, re.IGNORECASE)


def _event_in(clause: str) -> bool:
    for m in re.finditer(rf"\b({EVENT})\b", clause, re.IGNORECASE):
        before = clause[:m.start()]
        if _has(NEGATED, before) or _has(r"\bhistory of( \w+){0,2} $", before):
            continue
        happened = _has(rf"\b({HAPPENED})\b(\W+[\w-]+){{0,4}}\W*$", before) or _has(rf"^({EVENT_VERB})$", m[0])
        if happened and not _has(r"\bif\b|\bhow (common|often|likely)\b", before):
            return True
        if not _has(GENERAL, clause) and not _has(r"\b(can|could|does|will|may)\b", before):
            return True
    return False


def _unlisted_in(clause: str) -> bool:
    hit = _has(UNLISTED, clause)
    return bool(hit and not _has(GENERAL, clause) and not _has(NEGATED, clause[:hit.start()])
                and not _has(r"^\W*(can|could|does|should|will|may|which|what|when)\b", clause))


def screen(text: str) -> dict:
    """Reports found in a doctor's message, which of the four elements it has, and what is still to ask."""
    text = text or ""
    patient = _has(PATIENT, text)
    reports: list[dict] = []
    for s in sentences(text):
        clauses = re.split(r"[,;:]| but | however ", s)
        if patient and any(_event_in(c) or _unlisted_in(c) for c in clauses):
            reports.append({"kind": "adverse_event", "why": "A patient had a symptom while on treatment", "quote": s})
        if patient:
            for why, pattern in SPECIAL.items():
                hit = _has(pattern, s)
                if hit and not _has(GENERAL, s[:hit.start()]) and not (
                        why != "Lack of effect" and _has(NEGATED, s[:hit.start()])):
                    reports.append({"kind": "special_situation", "why": why, "quote": s})
        fault = _has(rf"\b({PACK})\b.*\b({FAULT})\b|\b({FAULT})\b.{{0,20}}\b({PACK})\b", s)
        asks = _has(r"^\W*(can|may|should|is it|could|how)\b", s) or _has(r"\b(if|whether)\b", s)
        if fault and not asks and not _has(r"\b(no|not|never|without|none)\b", s[max(0, fault.start() - 12):fault.end()]):
            reports.append({"kind": "quality_complaint", "why": "The product or its pack was faulty", "quote": s})

    unique: dict[str, dict] = {}
    for r in reports:
        if r["kind"] in unique:
            if r["quote"] not in unique[r["kind"]]["quotes"]:
                unique[r["kind"]]["quotes"].append(r["quote"])
        else:
            unique[r["kind"]] = {**r, "quotes": [r["quote"]], "label": LABELS[r["kind"]], "desk": DESKS[r["kind"]]}
    found = list(unique.values())

    serious = None
    if any(r["kind"] != "quality_complaint" for r in found):
        for s in sentences(text):
            hit = _has(SERIOUS, s)
            if hit and not _has(NEGATED, s[:hit.start()]) and not _has(r"\bif\b", s[:hit.start()]):
                serious = s
                break

    product = _has(PRODUCT, text)
    safety_report = next((r for r in found if r["kind"] != "quality_complaint"), None)
    elements = {"patient": patient[0] if patient else None, "reporter": "The doctor or pharmacist in the chat",
                "product": product[0] if product else None, "event": safety_report["quote"] if safety_report else None}
    ask = []
    if found:
        if not product:
            ask.append("which product it was")
        if safety_report:
            ask += ["when it started and how the patient is now"]
            if not _has(r"\b\d{1,3}[- ]years?[- ]old\b|\b\d{1,3} ?(yo|y/o)\b|\baged? \d", text):
                ask.append("the patient's age or initials")
        if "quality_complaint" in unique:
            if not _has(BATCH, text):
                ask.append("the batch number")
            ask.append("whether the faulty pack was kept")
    return {"reports": found, "elements": elements, "serious": serious, "to_ask": ask}


def clock(received: datetime, now: datetime, limit: str) -> dict:
    """Time left to hand a report over. It runs from the day the assistant got it, not from the day someone read it."""
    due = received + timedelta(days=1)
    if limit == "business_day":
        while due.weekday() >= 5:
            due += timedelta(days=1)
    left = int((due - now).total_seconds() // 60)
    return {"due": due, "late": left < 0, "minutes": abs(left), "day_15": received.date() + timedelta(days=15)}
