"""Synthetic held-out set: invented clinical text in four modalities, never real records."""
import hashlib
import random

LABELS = ["cardiac", "respiratory", "musculoskeletal", "neurologic"]
MODALITIES = ["visit_note", "radiology_report", "pathology_summary", "audio_transcript"]

SIGNS = {
    "cardiac": ["chest pressure radiating to the left arm", "palpitations on exertion",
                "ST depression on the tracing", "elevated troponin", "ankle edema and orthopnea",
                "reduced ejection fraction",
                "breathlessness when lying flat"],
    "respiratory": ["productive cough for two weeks", "wheeze with shortness of breath",
                    "low oxygen saturation on room air", "consolidation in the right lower lobe",
                    "obstructive changes on spirometry", "pleural effusion", "chest tightness with each cough"],
    "musculoskeletal": ["lumbar pain after lifting", "reduced range of motion in the shoulder",
                        "fracture line in the distal radius", "joint swelling with morning stiffness",
                        "degenerative disc changes at L4-L5", "tenderness over the patellar tendon", "neck strain with referred headache"],
    "neurologic": ["sudden left-sided weakness", "persistent headache with photophobia",
                   "tremor at rest and bradykinesia", "slurred speech and facial droop",
                   "episodes of altered awareness", "numbness in both feet", "numbness spreading from the lumbar region"],
}
FORMS = {
    "visit_note": "Visit note. Patient reports {a}. Also noted: {b}. Plan: review in four weeks.",
    "radiology_report": "Findings: {a}. Further comment: {b}. Impression: correlate clinically.",
    "pathology_summary": "Specimen review. Observed: {a}. Additional: {b}. No further sampling needed.",
    "audio_transcript": "[dictation] so the patient says {a} and, um, mentioned {b}, we will follow up.",
}
HISTORY = "History of {x}."


def _id(i: int) -> str:
    return "r" + hashlib.sha256(f"item-{i}".encode()).hexdigest()[:8]


def build(n_per_label: int = 10, seed: int = 7):
    rng = random.Random(seed)
    items, labels = [], {}
    i = 0
    for label in LABELS:
        for _ in range(n_per_label):
            a, b = rng.sample(SIGNS[label], 2)
            text = FORMS[MODALITIES[i % 4]].format(a=a, b=b)
            if rng.random() < 0.45:
                other = rng.choice([x for x in LABELS if x != label])
                text += " " + HISTORY.format(x=rng.choice(SIGNS[other]))
            items.append({"id": _id(i), "modality": MODALITIES[i % 4], "text": text})
            labels[_id(i)] = label
            i += 1
    order = list(range(len(items)))
    rng.shuffle(order)
    items = [items[j] for j in order]
    return items, labels


def dev_items():
    """Four public items (no labels) used for the onboarding smoke run."""
    items, _ = build(n_per_label=1, seed=99)
    return items
