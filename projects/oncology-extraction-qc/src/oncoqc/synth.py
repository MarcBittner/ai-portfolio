"""Invented oncology records. The generator knows the truth, so it is also the reference standard."""

import random
from dataclasses import dataclass, field

BATCHES = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
FAX_SITE = "Faxed community oncology"
SITES = ["Academic medical center", "Regional health system"]
PER_BATCH = 40

CANCERS = {
    "Breast cancer": ("HER2", ["Invasive ductal carcinoma of the left breast", "Invasive ductal carcinoma of the right breast"]),
    "Non-small cell lung cancer": ("EGFR", ["Adenocarcinoma of the lung (non-small cell)", "Non-small cell lung carcinoma, right upper lobe"]),
    "Colorectal cancer": ("KRAS", ["Adenocarcinoma of the sigmoid colon", "Adenocarcinoma of the rectum"]),
}
STAGES = ["IA", "IIA", "IIB", "IIIA", "IIIB", "IV"]
THERAPY = {
    "Breast cancer": ["trastuzumab", "letrozole", "paclitaxel"],
    "Non-small cell lung cancer": ["osimertinib", "pembrolizumab", "carboplatin"],
    "Colorectal cancer": ["FOLFOX", "capecitabine", "bevacizumab"],
}


@dataclass
class Document:
    doc_id: str
    title: str
    pages: list[str]


@dataclass
class Patient:
    pid: str
    batch: str
    site: str
    dx_year: int
    documents: list[Document] = field(default_factory=list)
    truth: dict[str, str] = field(default_factory=dict)


def _fax_stage(stage: str) -> str:
    roman = {"I": "1", "II": "2", "III": "3", "IV": "4"}
    head = stage.rstrip("AB")
    return roman[head] + stage[len(head):]


def _biomarker(rng: random.Random, name: str, fax: bool) -> tuple[str, str]:
    if name == "HER2":
        equivocal = 0.5 if fax else 0.08
        case = "equivocal_neg" if rng.random() < equivocal else rng.choice(["pos", "neg", "neg"])
        if case == "pos":
            return "Positive", "HER2 immunohistochemistry 3+ (positive)."
        if case == "neg":
            return "Negative", "HER2 immunohistochemistry 0 (negative)."
        return "Negative", "HER2 immunohistochemistry 2+, reflex FISH not amplified."
    if name == "EGFR":
        if rng.random() < 0.4:
            return "Positive", "Molecular panel: EGFR exon 19 deletion detected."
        if rng.random() < (0.7 if fax else 0.08):
            return "Negative", "Molecular panel: no EGFR mutation detected."
        return "Negative", "Molecular panel: EGFR wild type."
    if rng.random() < 0.4:
        return "Positive", "KRAS G12D mutation detected."
    return "Negative", "KRAS: wild type." if not fax else "KRAS no mutation detected."


def _patient(rng: random.Random, batch: str, index: int, site: str) -> Patient:
    pid = f"P-{batch[5:]}{index:03d}"
    fax = site == FAX_SITE
    cancer = rng.choice(list(CANCERS))
    marker, names = CANCERS[cancer]
    stage = rng.choice(STAGES)
    p = Patient(pid, batch, site, rng.choice([2024, 2025, 2026]))
    p.truth["diagnosis"] = cancer

    path = [f"SURGICAL PATHOLOGY\nDiagnosis ({p.dx_year}): {rng.choice(names)}."]
    value, sentence = _biomarker(rng, marker, fax)
    p.truth[marker] = value
    path.append(f"ANCILLARY STUDIES\n{sentence}")

    consult = []
    if rng.random() < 0.04:
        consult.append(f"FAMILY HISTORY\nMother had stage {rng.choice(['IIA', 'IV'])} ovarian cancer.")
    early = rng.choice([s for s in STAGES if s != stage])
    p.truth["stage_group"] = stage
    if rng.random() < 0.04:
        consult.append(f"STAGING\nClinical stage {early} at presentation.\nPathologic stage {stage} after surgery.")
    elif rng.random() < 0.05:
        consult.append(f"STAGING\nStage {stage} at diagnosis.\nPrior history: stage IA melanoma, excised 2015.")
    elif fax and rng.random() < 0.7:
        consult.append(f"STAGING\nAJCC stg grp {_fax_stage(stage)}.")
    else:
        consult.append(f"STAGING\nPathologic stage {stage}.")

    ecog = rng.choice([0, 1, 1, 2])
    if rng.random() < 0.9:
        p.truth["ecog"] = str(ecog)
        if fax and rng.random() < 0.5:
            consult.append(f"PERFORMANCE\nKarnofsky {100 - ecog * 20}.")
        else:
            consult.append(f"PERFORMANCE\nECOG {ecog}.")
    else:
        consult.append("PERFORMANCE\nPerformance status not recorded at this visit.")

    first, other = rng.sample(THERAPY[cancer], 2)
    p.truth["first_therapy"] = first
    if rng.random() < (0.2 if fax else 0.04):
        consult.append(f"PLAN\nDiscussed {other}; patient declined. Started {first}.")
    else:
        consult.append(f"PLAN\nStarted {first}.")

    title = "Faxed oncology consult" if fax else "Oncology consult"
    p.documents = [
        Document(f"{pid}-PATH", "Pathology report", path),
        Document(f"{pid}-ONC", title, consult),
    ]
    return p


def patients(seed: int = 11) -> list[Patient]:
    rng = random.Random(seed)
    out = []
    for n, batch in enumerate(BATCHES):
        for i in range(PER_BATCH):
            # A faxed source joins in November: the event the drift monitor has to catch.
            share = {4: 0.3, 5: 0.6}.get(n, 0.0)
            site = FAX_SITE if rng.random() < share else rng.choice(SITES)
            out.append(_patient(rng, batch, i, site))
    return out
