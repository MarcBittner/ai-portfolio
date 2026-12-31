"""The plan's medical policy library (made up) and lexical retrieval over it."""

import re

# Each criterion is a test the agent can run: kind, then its argument.
SECTIONS = [
    {"id": "IMG-01.v2", "policy": "IMG-01", "title": "Lumbar spine MRI (2023 edition)", "status": "retired",
     "text": "Lumbar MRI is covered after 2 weeks of physical therapy for low back pain.",
     "criteria": [("therapy_weeks", 2)]},
    {"id": "IMG-01.v3", "policy": "IMG-01", "title": "Lumbar spine MRI", "status": "in effect",
     "text": "Lumbar MRI needs at least 6 weeks of physical therapy and a new weakness on exam.",
     "criteria": [("therapy_weeks", 6), ("finding", "weakness")]},
    {"id": "DME-04.v1", "policy": "DME-04", "title": "CPAP device for sleep apnea", "status": "in effect",
     "text": "CPAP is covered when a sleep study shows an AHI of 15 or more.",
     "criteria": [("ahi", 15)]},
    {"id": "SUR-07.v1", "policy": "SUR-07", "title": "Knee arthroscopy for meniscal tear", "status": "in effect",
     "text": "Knee arthroscopy needs a meniscal tear on MRI and either locking of the joint or 6 weeks of physical therapy.",
     "criteria": [("finding", "meniscal tear"), ("locking_or_therapy", 6)]},
    {"id": "RX-12.v1", "policy": "RX-12", "title": "GLP-1 medication for type 2 diabetes", "status": "in effect",
     "text": "A GLP-1 medication needs type 2 diabetes, an HbA1c of 7.5 or more and at least 3 months of metformin.",
     "criteria": [("finding", "type 2 diabetes"), ("hba1c", 7.5), ("metformin_months", 3)]},
]


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def search(query, in_effect_only=True):
    """Ranks sections by shared words; the draft agent also searches retired editions, oldest first on a tie."""
    q = words(query)
    pool = [s for s in SECTIONS if s["status"] == "in effect" or not in_effect_only]
    scored = [(len(q & words(f"{s['policy']} {s['title']} {s['text']}")), s) for s in pool]
    return [s for score, s in sorted(scored, key=lambda x: -x[0]) if score]
