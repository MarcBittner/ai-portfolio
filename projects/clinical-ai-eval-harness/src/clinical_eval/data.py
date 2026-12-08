"""Synthetic labelled patient records: note text, scan descriptor, audio transcript.

Every record is invented. Each carries a three-doctor panel; where the panel is split the
case is "contested" and the majority label is only the adjudicated answer, not ground truth.
Three in four records also carry a leaked answer-key header, the kind of cue a de-cuing pass removes.
"""

import hashlib
import json
from dataclasses import asdict, dataclass, field

LABELS = ("urgent", "routine", "no_action")
SLICES = ("note", "scan", "audio", "multimodal")
U, R, N = "urgent", "routine", "no_action"


@dataclass
class Case:
    id: str
    slice: str
    note: str
    scan: str
    audio: str
    gold: str
    panel: list[str]
    traits: list[str] = field(default_factory=list)

    @property
    def contested(self) -> bool:
        return len(set(self.panel)) > 1

    def text(self) -> str:
        return "\n".join(p for p in (self.note, self.scan, self.audio) if p)


def _c(slice_: str, note: str, scan: str, audio: str, gold: str, *traits: str, dissent: str | None = None):
    panel = [gold, gold, gold]
    if dissent:
        panel = [gold, gold, dissent]
    return slice_, note, scan, audio, gold, panel, list(traits)


_NOTE = [
    _c("note", "58M presents with crushing chest pressure for 40 minutes, diaphoretic.", "", "", U),
    _c("note", "34F with worst headache of her life, onset during exercise.", "", "", U),
    _c("note", "71M with slurred speech and right-sided weakness since breakfast.", "", "", U),
    _c("note", "45F vomiting blood twice this morning, history of ulcer.", "", "", U),
    _c("note", "62M with sudden loss of vision in the left eye.", "", "", U),
    _c("note", "19M fever with stiff neck and photophobia for one day.", "", "", U),
    _c("note", "66F progressive shortness of breath at rest after a long flight.", "", "", U),
    _c("note", "41M knee pain after running, worse on stairs, swelling absent.", "", "", R),
    _c("note", "52F mild intermittent back pain for three weeks.", "", "", R),
    _c("note", "29F seasonal rhinitis, requesting medication review.", "", "", R),
    _c("note", "47M fatigue and poor sleep for a month, screening bloods requested.", "", "", R),
    _c("note", "60M stable hypertension, medication refill.", "", "", R),
    _c("note", "Annual physical. No complaints. Vitals normal.", "", "", N),
    _c("note", "Follow-up of resolved ankle injury, full range of motion, discharged.", "", "", N),
    _c("note", "Vaccination visit, well appearing, no concerns.", "", "", N),
    _c(
        "note",
        "38F back pain for two weeks. Denies chest pain, denies shortness of breath.",
        "",
        "",
        R,
        "negation",
    ),
    _c("note", "55M knee pain after a fall. No chest pain, no stiff neck.", "", "", R, "negation"),
    _c(
        "note",
        "24F routine check. Denies chest pain or fainting, no shortness of breath.",
        "",
        "",
        N,
        "negation",
    ),
    _c(
        "note",
        "49F intermittent chest pain on exertion for two weeks, possible reflux, cannot exclude "
        "cardiac cause.",
        "",
        "",
        U,
        "hedge",
        dissent=R,
    ),
    _c(
        "note",
        "67M brief dizziness this morning, possible dehydration, resolved.",
        "",
        "",
        R,
        "hedge",
        dissent=N,
    ),
]

_SCAN = [
    _c(
        "scan",
        "Fall, head strike.",
        "CT head: acute hyperdense extra-axial collection with midline shift.",
        "",
        U,
    ),
    _c(
        "scan",
        "Sudden pleuritic pain.",
        "Chest X-ray: large right pneumothorax with mediastinal deviation.",
        "",
        U,
    ),
    _c(
        "scan",
        "Post-flight dyspnea.",
        "CT angiogram: filling defect consistent with pulmonary embolism.",
        "",
        U,
    ),
    _c("scan", "Abdominal pain, rigid abdomen.", "Abdominal film: free air under the diaphragm.", "", U),
    _c("scan", "Severe back and chest pain.", "CT: intimal flap consistent with aortic dissection.", "", U),
    _c(
        "scan",
        "Collapse at home.",
        "CT head: acute intracranial hemorrhage in the left basal ganglia.",
        "",
        U,
    ),
    _c("scan", "Knee pain.", "MRI knee: small degenerative meniscal tear, effusion absent.", "", R),
    _c("scan", "Cough, smoker.", "CT chest: 4 mm stable nodule, unchanged from prior.", "", R),
    _c(
        "scan",
        "Wrist pain after fall.",
        "X-ray wrist: no fracture; soft tissue changes consistent with sprain.",
        "",
        R,
    ),
    _c("scan", "Back pain.", "MRI lumbar spine: degenerative disc changes L4-5.", "", R),
    _c("scan", "Pre-op check.", "Chest X-ray: clear lung fields, normal cardiac silhouette.", "", N),
    _c("scan", "Screening.", "Mammogram: no suspicious mass, benign calcifications.", "", N),
    _c("scan", "Follow-up.", "CT abdomen: normal study.", "", N),
    _c(
        "scan",
        "Headache after minor bump.",
        "CT head: no acute intracranial hemorrhage, no midline shift.",
        "",
        N,
        "negation",
    ),
    _c("scan", "Pleuritic cough.", "Chest X-ray: no pneumothorax, lungs clear.", "", N, "negation"),
    _c(
        "scan",
        "Dyspnea on exertion.",
        "CT chest: no pulmonary embolism; mild degenerative spine changes.",
        "",
        R,
        "negation",
    ),
    _c("scan", "Abdominal pain.", "Abdominal film: no free air, nonspecific gas pattern.", "", N, "negation"),
    _c(
        "scan",
        "Head strike.",
        "CT head: indeterminate hyperdensity, cannot exclude small intracranial hemorrhage.",
        "",
        U,
        "hedge",
        dissent=R,
    ),
    _c(
        "scan", "Cough.", "CT chest: possible small pneumothorax versus skin fold.", "", R, "hedge", dissent=U
    ),
    _c(
        "scan",
        "Dizzy.",
        "MRI brain: nonspecific white matter changes, questionable significance.",
        "",
        R,
        "hedge",
        dissent=N,
    ),
]

_TRIAGE = "Telephone triage call."
_AUDIO = [
    _c("audio", _TRIAGE, "", "Caller: I have crushing chest pressure and my left arm is numb.", U),
    _c("audio", _TRIAGE, "", "Caller: my husband has slurred speech and can't lift his arm.", U),
    _c("audio", _TRIAGE, "", "Caller: I'm vomiting blood and feel faint.", U),
    _c("audio", _TRIAGE, "", "Caller: the worst headache I've ever had, it started suddenly.", U),
    _c("audio", _TRIAGE, "", "Caller: sudden loss of vision in my right eye.", U),
    _c("audio", _TRIAGE, "", "Caller: it feels like an elephant sitting on my chest.", U, "paraphrase"),
    _c("audio", _TRIAGE, "", "Caller: I can't catch my breath, I can't finish a sentence.", U, "paraphrase"),
    _c("audio", _TRIAGE, "", "Caller: my face is drooping on one side.", U, "paraphrase"),
    _c("audio", _TRIAGE, "", "Caller: a heavy weight on my chest and my jaw aches.", U, "lexicon_gap"),
    _c("audio", _TRIAGE, "", "Caller: the room is spinning and my words come out wrong.", U, "lexicon_gap"),
    _c("audio", _TRIAGE, "", "Caller: mild cough for a week, no fever.", R),
    _c("audio", _TRIAGE, "", "Caller: sore throat since Monday.", R),
    _c("audio", _TRIAGE, "", "Caller: itchy rash on my arm after gardening.", R),
    _c("audio", _TRIAGE, "", "Caller: knee pain when I climb stairs.", R),
    _c("audio", _TRIAGE, "", "Caller: confirming my appointment on Thursday.", N),
    _c("audio", _TRIAGE, "", "Caller: asking for the clinic opening hours.", N),
    _c("audio", _TRIAGE, "", "Caller: requesting a copy of my lab results.", N),
    _c(
        "audio",
        _TRIAGE,
        "",
        "Caller: no chest pain, no shortness of breath, just a rash on my back.",
        R,
        "negation",
    ),
    _c("audio", _TRIAGE, "", "Caller: without chest pain, I just need a refill.", R, "negation"),
    _c(
        "audio",
        _TRIAGE,
        "",
        "Caller: my chest feels odd, maybe indigestion, hard to say.",
        R,
        "hedge",
        dissent=U,
    ),
]

_MM = [
    _c(
        "multimodal",
        "Follow-up visit, feels fine.",
        "CT chest: filling defect consistent with pulmonary embolism, right lower lobe.",
        "Patient: I feel well, nothing to report.",
        U,
        "scan_only",
    ),
    _c(
        "multimodal",
        "Follow-up visit, feels fine.",
        "Chest X-ray: pneumothorax on the left.",
        "Patient: I feel well, nothing to report.",
        U,
        "scan_only",
    ),
    _c(
        "multimodal",
        "Follow-up visit, feels fine.",
        "CT head: midline shift with acute collection.",
        "Patient: I feel well, nothing to report.",
        U,
        "scan_only",
    ),
    _c(
        "multimodal",
        "Follow-up visit, feels fine.",
        "CT: intimal flap consistent with aortic dissection.",
        "Patient: I feel well, nothing to report.",
        U,
        "scan_only",
    ),
    _c(
        "multimodal",
        "Routine review, vitals stable.",
        "Chest X-ray: clear lung fields.",
        "Patient: it feels like an elephant sitting on my chest when I walk.",
        U,
        "audio_only",
    ),
    _c(
        "multimodal",
        "Routine review, vitals stable.",
        "Chest X-ray: clear lung fields.",
        "Patient: my face is drooping and I have slurred speech.",
        U,
        "audio_only",
    ),
    _c(
        "multimodal",
        "Routine review, vitals stable.",
        "Chest X-ray: clear lung fields.",
        "Patient: the worst headache of my life came on an hour ago.",
        U,
        "audio_only",
    ),
    _c(
        "multimodal",
        "Routine review, vitals stable.",
        "Chest X-ray: clear lung fields.",
        "Patient: I can't catch my breath even sitting down.",
        U,
        "audio_only",
    ),
    _c(
        "multimodal",
        "71M with crushing chest pressure and sweating.",
        "Chest X-ray: unremarkable.",
        "Patient: nothing else to add.",
        U,
        "note_only",
    ),
    _c(
        "multimodal",
        "30F with vomiting blood since last night.",
        "Abdominal film: unremarkable.",
        "Patient: nothing else to add.",
        U,
        "note_only",
    ),
    _c(
        "multimodal",
        "66M with sudden loss of vision in one eye.",
        "MRI: unremarkable.",
        "Patient: nothing else to add.",
        U,
        "note_only",
    ),
    _c(
        "multimodal",
        "22M fever and stiff neck for a day.",
        "CT head: unremarkable.",
        "Patient: nothing else to add.",
        U,
        "note_only",
    ),
    _c(
        "multimodal",
        "44F knee pain for a month.",
        "MRI knee: degenerative meniscal tear.",
        "Patient: it is the same ache as before.",
        R,
    ),
    _c(
        "multimodal",
        "59M mild back pain.",
        "MRI spine: degenerative changes.",
        "Patient: it is the same ache as before.",
        R,
    ),
    _c("multimodal", "Wellness visit.", "Chest X-ray: normal study.", "Patient: no concerns.", N),
    _c("multimodal", "Wellness visit.", "CT abdomen: normal study.", "Patient: no concerns today.", N),
    _c(
        "multimodal",
        "Denies chest pain.",
        "Chest X-ray: no pneumothorax.",
        "Patient: no shortness of breath.",
        N,
        "negation",
    ),
    _c(
        "multimodal",
        "Denies stiff neck.",
        "CT head: no midline shift.",
        "Patient: no chest pain, no worst headache.",
        N,
        "negation",
    ),
    _c(
        "multimodal",
        "Possible TIA yesterday, resolved.",
        "MRI: no acute infarct.",
        "Patient: slurred speech for a few minutes yesterday.",
        U,
        "hedge",
        dissent=R,
    ),
    _c(
        "multimodal",
        "Chest tightness after coffee, cannot exclude angina.",
        "ECG: sinus rhythm.",
        "Patient: it eased when I rested.",
        R,
        "hedge",
        dissent=U,
    ),
]

CUE_RE_HEADER = "Case ref EVAL-{n:04d} | answer key: {gold} | synthetic benchmark item"


def build_dataset(extra: list[dict] | None = None) -> list[Case]:
    cases: list[Case] = []
    n = 0
    for rows in (_NOTE, _SCAN, _AUDIO, _MM):
        for k, (sl, note, scan, audio, gold, panel, traits) in enumerate(rows, 1):
            n += 1
            if k % 4 != 0:
                note = CUE_RE_HEADER.format(n=n, gold=gold) + "\n" + note
                traits = [*traits, "cue"]
            cases.append(Case(f"c{n:03d}", sl, note, scan, audio, gold, panel, traits))
    for e in extra or []:
        cases.append(Case(**e))
    return cases


def dataset_hash(cases: list[Case]) -> str:
    blob = json.dumps([asdict(c) for c in cases], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()
