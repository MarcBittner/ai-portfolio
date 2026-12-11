"""Synthetic commercial-trucking bodily-injury claim notes with labels, and the extractor versions under release."""

from __future__ import annotations

import re

FIELDS = ("body_part", "opioid", "surgery", "attorney")

BODY_PARTS = {"lower back": "back", "lumbar": "back", "back": "back", "shoulder": "shoulder", "rotator cuff": "shoulder",
              "knee": "knee", "meniscus": "knee", "wrist": "wrist", "carpal": "wrist", "neck": "neck", "cervical": "neck"}
OPIOIDS = ("oxycodone", "hydrocodone", "tramadol", "morphine", "oxycontin", "norco", "percocet")
SURGERY = ("surgery recommended", "recommend arthroscopy", "surgical consult", "fusion advised", "scheduled for surgery")
ATTORNEY = ("attorney", "counsel", "law office", "represented by")

_PARTS = [("strained lower back when a tractor-trailer rear-ended her sedan", "back"), ("lumbar pain after a sideswipe on the interstate", "back"),
          ("right shoulder pain, suspected rotator cuff tear, from the seat belt in a box-truck crash", "shoulder"), ("shoulder strain after a truck jackknifed into her lane", "shoulder"),
          ("left knee struck the dashboard in an intersection crash with a semi", "knee"), ("meniscus injury when a trailer swung into his parked car", "knee"),
          ("wrist fracture bracing on the wheel as a tractor-trailer merged", "wrist"), ("carpal tunnel symptoms since a low-speed fleet truck impact", "wrist"),
          ("neck pain after a rear-end collision with a fleet tractor", "neck"), ("cervical strain from a yard-truck collision at the terminal", "neck")]
_MEDS = [("Ibuprofen 600 mg.", False), ("Started oxycodone 5 mg.", True), ("Naproxen as needed.", False),
         ("Refilled hydrocodone.", True), ("Ice and rest.", False), ("Tramadol prescribed at discharge.", True), ("Continues Norco nightly.", True)]
_PLAN = [("Physical therapy twice weekly.", False), ("Surgery recommended by orthopedics.", True), ("Off work for two weeks.", False),
         ("Surgical consult ordered.", True), ("Follow up in 10 days.", False)]
_LEGAL = [("No legal involvement.", False), ("Letter of representation: claimant now represented by a law office.", True), ("Driver statement and dashcam video collected.", False),
          ("Letter received from claimant's attorney.", True)]


def _build() -> list[dict]:
    out = []
    for i in range(40):
        part, label = _PARTS[i % len(_PARTS)]
        med, opioid = _MEDS[(i * 3) % len(_MEDS)]
        plan, surgery = _PLAN[(i * 2 + i // 5) % len(_PLAN)]
        legal, attorney = _LEGAL[(i + i // 4) % len(_LEGAL)]
        # "No legal involvement" must not trip a keyword extractor.
        out.append({"id": f"CN-{1000 + i}", "text": f"Claimant reports {part}. {med} {plan} {legal}",
                    "labels": {"body_part": label, "opioid": opioid, "surgery": surgery, "attorney": attorney}})
    return out


NOTES = _build()


def extract(text: str, opioids: tuple[str, ...] = OPIOIDS) -> dict:
    low = text.lower()
    part = next((v for k, v in BODY_PARTS.items() if re.search(rf"\b{k}\b", low)), "other")
    return {"body_part": part, "opioid": any(w in low for w in opioids), "surgery": any(w in low for w in SURGERY),
            "attorney": any(w in low for w in ATTORNEY)}


VERSIONS = {
    "v1": lambda t: extract(t, ("oxycodone", "hydrocodone", "tramadol", "morphine", "oxycontin", "percocet", "norco")) | {"surgery": "surgery recommended" in t.lower()},
    "v2": extract,
    # The regression: a "cleaner" drug list that lost the brand names and tramadol. Overall accuracy barely moves.
    "v3": lambda t: extract(t, ("oxycodone", "hydrocodone", "morphine")),
}
