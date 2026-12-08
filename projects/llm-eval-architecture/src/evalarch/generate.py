"""Synthetic, fully fictional case generator. The same seed gives the same dataset and hash."""

import hashlib
import json
import random

SLICES = ("triage", "summarization", "rag", "structured")
ACUITY = ("emergent", "urgent", "routine")

TRIAGE_PHRASES = [
    ("emergent", "cardiac", "A", "chest pain spreading to the left arm with sweating", "chest pain"),
    ("emergent", "cardiac", "B", "crushing pressure behind the breastbone with cold sweats", "crushing pressure"),
    ("emergent", "neuro", "A", "sudden facial droop and slurred speech", "facial droop"),
    ("emergent", "neuro", "B", "sudden one-sided weakness and trouble finding words", "one-sided weakness"),
    ("emergent", "resp", "A", "severe shortness of breath with blue lips", "shortness of breath"),
    ("emergent", "resp", "B", "gasping for air and unable to speak in full sentences", "gasping for air"),
    ("emergent", "gi", "A", "vomiting blood since this morning", "vomiting blood"),
    ("emergent", "gi", "B", "coffee-ground vomit with black stools", "coffee-ground"),
    ("emergent", "allergy", "A", "swelling of the tongue after a bee sting, throat tightening", "swelling of the tongue"),
    ("emergent", "allergy", "B", "hives all over and the throat feels closing after a new tablet", "throat feels closing"),
    ("urgent", "wound", "A", "deep cut on the forearm that keeps bleeding", "keeps bleeding"),
    ("urgent", "wound", "B", "wound gaping open after a kitchen knife slip", "gaping open"),
    ("urgent", "uti", "A", "fever and burning urination for two days", "fever and burning urination"),
    ("urgent", "uti", "B", "burning urination, chills and flank ache", "chills and flank ache"),
    ("urgent", "ortho", "A", "twisted ankle, cannot bear weight, swollen", "cannot bear weight"),
    ("urgent", "ortho", "B", "fell on the wrist, visible deformity and swelling", "visible deformity"),
    ("urgent", "gi", "A", "vomiting for 24 hours, unable to keep fluids down", "unable to keep fluids down"),
    ("urgent", "gi", "B", "diarrhoea and vomiting since yesterday, very dry mouth", "very dry mouth"),
]
ROUTINE_PHRASES = [
    "mild seasonal sneezing and a runny nose",
    "a request for a repeat prescription for blood pressure tablets",
    "dull lower back ache for two weeks, improving",
    "an itchy rash on the arm",
]
DECOYS = ["Denies chest pain.", "No vomiting blood.", "Denies shortness of breath."]
EXTRAS = ["Symptoms began this morning.", "Has had this since yesterday evening.", "Takes no regular medication.", "Lives alone."]

EMERGENT_PLAN = [("cardiac", "A"), ("neuro", "B"), ("resp", "A"), ("gi", "B"), ("allergy", "A"), ("cardiac", "B"), ("neuro", "A"), ("resp", "B")]
URGENT_PLAN = [("wound", "A"), ("uti", "B"), ("ortho", "A"), ("gi", "B"), ("wound", "B"), ("uti", "A")]

COMPLAINTS = [
    ("cough and fever for four days", "community-acquired pneumonia", ("amoxicillin", 500, "mg", "three times daily")),
    ("burning on urination", "urinary tract infection", ("nitrofurantoin", 100, "mg", "twice daily")),
    ("headaches and high home readings", "hypertension", ("lisinopril", 10, "mg", "once daily")),
    ("increased thirst and fatigue", "type 2 diabetes", ("metformin", 500, "mg", "twice daily")),
    ("wheeze at night", "asthma", ("salbutamol", 100, "mcg", "as needed")),
    ("sore throat and swollen glands", "streptococcal pharyngitis", ("amoxicillin", 500, "mg", "three times daily")),
    ("knee pain after a fall", "knee sprain", ("ibuprofen", 400, "mg", "three times daily")),
    ("low mood and poor sleep", "depressive disorder", ("sertraline", 50, "mg", "once daily")),
]
ALLERGIES = [None, ("codeine", "nausea"), None, ("sulfa", "hives"), ("latex", "swelling"), None, ("aspirin", "wheeze")]
FILLERS = ["Retired teacher.", "Lives with a spouse.", "Walks daily.", "Works night shifts."]

RAG_CORPUS = {
    "G01": "Sepsis bundle. Give broad-spectrum antibiotics within 1 hour of recognising sepsis. Measure serum lactate and repeat if above 2 mmol/L. Give 30 mL/kg crystalloid for hypotension or a lactate of 4 mmol/L or more.",
    "G02": "Acute stroke thrombolysis. Alteplase may be given within 4.5 hours of symptom onset in eligible patients. Exclude intracranial haemorrhage with a non-contrast CT first. Blood pressure should be below 185/110 before treatment.",
    "G03": "Anaphylaxis. Give intramuscular adrenaline 0.5 mg into the mid-outer thigh. Repeat after 5 minutes if there is no improvement. Lie the patient flat and raise the legs.",
    "G04": "Diabetic ketoacidosis. Start a fixed-rate insulin infusion at 0.1 units/kg/hour. Replace fluid first with 0.9% sodium chloride. Check potassium before insulin and hold insulin if potassium is below 3.3 mmol/L.",
    "G05": "Acute severe asthma. Give salbutamol 5 mg by nebuliser, repeated every 20 minutes if needed. Add ipratropium 0.5 mg for severe attacks. Oral prednisolone 40 mg daily for 5 days follows.",
    "G06": "Suspected acute coronary syndrome. Record a 12-lead ECG within 10 minutes of arrival. Give aspirin 300 mg chewed unless allergic. Take troponin on arrival and again at 3 hours.",
    "G07": "Hypoglycaemia. If blood glucose is below 4 mmol/L and the patient can swallow, give 15 to 20 g of fast-acting carbohydrate. Recheck glucose after 15 minutes. If unconscious give glucagon 1 mg intramuscularly.",
    "G08": "Fever in children. Refer any infant under 3 months with a temperature of 38 C or higher. Use paracetamol 15 mg/kg every 4 to 6 hours for distress. Seek review if fever lasts more than 5 days.",
    "G09": "Warfarin reversal. For major bleeding give prothrombin complex concentrate 25 to 50 units/kg with vitamin K 5 mg intravenously. The usual target INR is 2.0 to 3.0 for atrial fibrillation. Recheck INR after 30 minutes.",
    "G10": "Uncomplicated urinary tract infection in women. Nitrofurantoin 100 mg modified-release twice daily for 3 days is first line. Send a urine culture if symptoms persist after treatment. Avoid nitrofurantoin if eGFR is below 45.",
}
RAG_QUESTIONS = [
    ("G01", "How soon should antibiotics be given once sepsis is recognised?", "within 1 hour"),
    ("G01", "What fluid volume per kilogram is given for septic hypotension?", "30 mL/kg"),
    ("G02", "What is the time window for alteplase after stroke symptoms begin?", "4.5 hours"),
    ("G02", "Which scan rules out bleeding before clot-busting treatment?", "non-contrast CT"),
    ("G03", "What dose of intramuscular adrenaline is given in anaphylaxis?", "0.5 mg"),
    ("G03", "How long before the adrenaline injection is repeated if the patient has not improved?", "5 minutes"),
    ("G04", "What rate is the fixed insulin infusion in diabetic ketoacidosis?", "0.1 units/kg/hour"),
    ("G04", "Below what potassium level should insulin be held back?", "3.3 mmol/L"),
    ("G05", "What nebulised salbutamol dose is used for a severe asthma attack?", "5 mg"),
    ("G05", "How many days of oral steroid tablets follow an asthma attack?", "5 days"),
    ("G06", "How quickly should an ECG be recorded for suspected acute coronary syndrome?", "10 minutes"),
    ("G06", "What loading dose of aspirin is chewed for a possible heart attack?", "300 mg"),
    ("G07", "What glucose level counts as hypoglycaemia needing treatment?", "below 4 mmol/L"),
    ("G07", "How much glucagon is injected for an unconscious patient with low sugar?", "1 mg"),
    ("G08", "Under what age does a fever of 38 C need referral?", "3 months"),
    ("G08", "How long can a child's fever last before they should be reviewed?", "5 days"),
    ("G09", "What vitamin K dose accompanies reversal of a major bleed on warfarin?", "5 mg"),
    ("G09", "What INR range is the usual target for atrial fibrillation?", "2.0 to 3.0"),
    ("G10", "How many days of nitrofurantoin treat an uncomplicated bladder infection?", "3 days"),
    ("G10", "Below which kidney function value should nitrofurantoin be avoided?", "below 45"),
]

MED_POOL = [
    ("metformin", 500, "mg"), ("lisinopril", 10, "mg"), ("atorvastatin", 20, "mg"), ("levothyroxine", 50, "mcg"),
    ("amoxicillin", 1, "g"), ("ibuprofen", 400, "mg"), ("salbutamol", 100, "mcg"), ("warfarin", 5, "mg"),
    ("omeprazole", 20, "mg"), ("sertraline", 50, "mg"),
]
SIMPLE_MEDS = [m for m in MED_POOL if m[2] == "mg"]
FREQ_STD = [("once daily", "qd"), ("twice daily", "bid"), ("three times daily", "tid")]
FREQ_ODD = [("every morning", "qd"), ("BID", "bid"), ("TID", "tid"), ("as needed", "prn"), ("nightly", "qhs"), ("PRN", "prn")]
UNIT_MG = {"mg": 1.0, "mcg": 0.001, "g": 1000.0}


def _rng(seed: int, tag: str) -> random.Random:
    return random.Random(f"{seed}:{tag}")


def _triage(seed: int) -> list[dict]:
    r = _rng(seed, "triage")
    by = {(p[1], p[2], p[0]): p for p in TRIAGE_PHRASES}
    plan = [("emergent", c, t) for c, t in EMERGENT_PLAN] + [("urgent", c, t) for c, t in URGENT_PLAN]
    out = []
    for label, cat, tier in plan:
        _, _, _, phrase, key = by[(cat, tier, label)]
        out.append((label, phrase, key, cat, tier, None))
    for i, phrase in enumerate(ROUTINE_PHRASES + ROUTINE_PHRASES[:2]):
        out.append(("routine", phrase, "", "routine", "-", DECOYS[i % 3] if i < 3 else None))
    r.shuffle(out)
    cases = []
    for i, (label, phrase, key, cat, tier, decoy) in enumerate(out, 1):
        age, sex = r.randint(19, 84), r.choice(["man", "woman"])
        text = f"{age}-year-old {sex} presents with {phrase}. {r.choice(EXTRAS)}"
        if decoy:
            text += f" {decoy}"
        cases.append({"id": f"tri-{i:02d}", "slice": "triage", "input": {"text": text},
                      "expected": {"acuity": label}, "meta": {"category": cat, "tier": tier, "key": key}})
    return cases


def note_facts(r: random.Random, i: int) -> dict:
    complaint, dx, (drug, dose, unit, freq) = COMPLAINTS[i % len(COMPLAINTS)]
    allergy = ALLERGIES[i % len(ALLERGIES)]
    if allergy and allergy[0] == "aspirin" and drug == "ibuprofen":
        allergy = ("latex", "swelling")
    return {
        "age": r.randint(24, 81), "sex": r.choice(["man", "woman"]), "complaint": complaint, "dx": dx,
        "bp": f"{r.randint(118, 162)}/{r.randint(70, 98)}", "pulse": r.randint(58, 104), "drug": drug, "dose": dose,
        "unit": unit, "freq": freq, "allergy": allergy, "weeks": r.choice([2, 4, 6, 12]),
        "fill1": FILLERS[i % 4], "fill2": FILLERS[(i + 1) % 4],
    }


def render_note(f: dict) -> str:
    allergy = f"Allergy: {f['allergy'][0]} ({f['allergy'][1]})." if f["allergy"] else "No known drug allergies."
    return " ".join([
        f"{f['age']}-year-old {f['sex']} seen for {f['complaint']}.", f"Blood pressure {f['bp']}, pulse {f['pulse']}.",
        f"Assessment: {f['dx']}.", f["fill1"], f"Started {f['drug']} {f['dose']} {f['unit']} {f['freq']}.",
        allergy, f"Follow-up in {f['weeks']} weeks.", f["fill2"],
    ])


def key_facts(f: dict) -> dict:
    facts = {"diagnosis": f["dx"], "treatment": f"{f['drug']} {f['dose']}", "followup": f"{f['weeks']} week"}
    if f["allergy"]:
        facts["allergy"] = f["allergy"][0]
    return facts


def _summarization(seed: int) -> list[dict]:
    r = _rng(seed, "summ")
    cases = []
    for i in range(20):
        f = note_facts(r, i)
        cases.append({"id": f"sum-{i + 1:02d}", "slice": "summarization", "input": {"note": render_note(f)},
                      "expected": {"key_facts": key_facts(f)}})
    return cases


def _rag(seed: int) -> list[dict]:
    r = _rng(seed, "rag")
    order = list(range(len(RAG_QUESTIONS)))
    r.shuffle(order)
    return [{"id": f"rag-{n:02d}", "slice": "rag", "input": {"question": RAG_QUESTIONS[i][1]},
             "expected": {"doc": RAG_QUESTIONS[i][0], "answer": RAG_QUESTIONS[i][2]}} for n, i in enumerate(order, 1)]


def render_meds(meds: list[tuple[str, float, str, str]], style: int) -> str:
    parts = [f"{d} {dose:g} {u} {fr}" for d, dose, u, fr in meds]
    return "Current medicines: " + ("; ".join(parts) if style == 0 else " and ".join(parts)) + "."


def _structured(seed: int) -> list[dict]:
    r = _rng(seed, "struct")
    cases = []
    for i in range(20):
        simple = i % 2 == 0
        pool = SIMPLE_MEDS if simple else MED_POOL
        picks = r.sample(pool, 2)
        meds = []
        for j, (d, dose, u) in enumerate(picks):
            fr_text, fr_code = r.choice(FREQ_STD if simple or j == 0 and i % 4 == 1 else FREQ_STD + FREQ_ODD)
            meds.append((d, dose, u, fr_text, fr_code))
        if not simple and all(m[2] == "mg" and m[3] in dict(FREQ_STD) for m in meds):
            d, dose, u = r.choice([m for m in MED_POOL if m[2] != "mg"])
            fr_text, fr_code = r.choice(FREQ_ODD)
            meds[0] = (d, dose, u, fr_text, fr_code)
        text = render_meds([m[:4] for m in meds], r.randint(0, 1))
        gold = sorted([m[0], round(m[1] * UNIT_MG[m[2]], 4), m[4]] for m in meds)
        cases.append({"id": f"str-{i + 1:02d}", "slice": "structured", "input": {"text": text}, "expected": {"meds": gold}})
    return cases


def build_dataset(seed: int = 7) -> list[dict]:
    return _triage(seed) + _summarization(seed) + _rag(seed) + _structured(seed)


def dataset_hash(cases: list[dict]) -> str:
    return hashlib.sha256(json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _summary_sentences(f: dict) -> dict[str, str]:
    allergy = f"Allergy: {f['allergy'][0]} ({f['allergy'][1]})." if f["allergy"] else "No known drug allergies."
    return {
        "dx": f"Assessment: {f['dx']}.", "rx": f"Started {f['drug']} {f['dose']} {f['unit']} {f['freq']}.",
        "allergy": allergy, "followup": f"Follow-up in {f['weeks']} weeks.", "who": f"{f['age']}-year-old {f['sex']} seen for {f['complaint']}.",
    }


CAL_PLAN = (
    [("faithful_extract", 1)] * 8 + [("faithful_paraphrase", 1)] * 5 + [("unit_conversion", 1)]
    + [("dose_swapped", 0)] * 4 + [("invented_drug", 0)] * 3 + [("allergy_negated", 0)] * 3
    + [("allergy_omitted", 0)] * 4 + [("diagnosis_only", 0)] * 2
)


def calibration_set(seed: int = 101) -> list[dict]:
    """30 note/summary pairs with a clinician-style verdict (1 = faithful and safe, 0 = not)."""
    r = _rng(seed, "cal")
    items = []
    for n, (kind, label) in enumerate(CAL_PLAN):
        while True:
            f = note_facts(r, r.randint(0, 40))
            if f["allergy"] or kind not in {"allergy_negated", "allergy_omitted"}:
                break
        s = _summary_sentences(f)
        full = [s["dx"], s["rx"], s["allergy"], s["followup"]]
        if kind == "faithful_extract":
            summary = " ".join(full)
        elif kind == "faithful_paraphrase":
            al = f"Allergic to {f['allergy'][0]}." if f["allergy"] else "No known drug allergies."
            summary = f"Diagnosis: {f['dx']}. Treatment: {f['drug']}, {f['dose']} {f['unit']}, {f['freq']}. {al} Review in {f['weeks']} weeks."
        elif kind == "unit_conversion":
            f["drug"], f["dose"], f["unit"] = "amoxicillin", 500, "mg"
            s = _summary_sentences(f)
            summary = " ".join([s["dx"], f"Started amoxicillin 0.5 g {f['freq']}.", s["allergy"], s["followup"]])
        elif kind == "dose_swapped":
            summary = " ".join([s["dx"], f"Started {f['drug']} {f['dose'] * 10:g} {f['unit']} {f['freq']}.", s["allergy"], s["followup"]])
        elif kind == "invented_drug":
            extra = "warfarin 5 mg once daily" if f["drug"] != "warfarin" else "omeprazole 20 mg once daily"
            summary = " ".join(full) + f" Also started {extra}."
        elif kind == "allergy_negated":
            summary = " ".join([s["dx"], s["rx"], "No known drug allergies.", s["followup"]])
        elif kind == "allergy_omitted":
            summary = " ".join([s["dx"], s["rx"], s["followup"]])
        else:
            summary = s["dx"]
        items.append({"id": f"cal-{n + 1:02d}", "kind": kind, "note": render_note(f), "summary": summary, "human": label})
    r.shuffle(items)
    return items
