"""The fix classes a denied claim can be put right with, and whether bulk work may apply one.

Bulk work may only apply a correction that has a single right answer the practice already holds:
the provider's NPI from its own directory, or the payer's unit limit from the fee schedule.
Anything that changes who the payer thinks the patient is, or what was clinically done, waits
for a person.
"""

FIX_CLASSES = {
    "npi": {"label": "Correct rendering provider NPI", "bulk": True,
            "source": "the practice's provider directory"},
    "units": {"label": "Reduce units to the payer limit", "bulk": True,
              "source": "the unit limit on the fee schedule"},
    "modifier": {"label": "Correct the procedure modifier", "bulk": False, "source": ""},
    "coverage": {"label": "Point the claim at verified coverage", "bulk": False, "source": ""},
    "auth": {"label": "Attach the prior authorisation number", "bulk": False, "source": ""},
    "diagnosis": {"label": "Correct the diagnosis pointer", "bulk": False, "source": ""},
    "appeal": {"label": "Write an appeal", "bulk": False, "source": ""},
}

NEVER_BULK = {key for key, value in FIX_CLASSES.items() if not value["bulk"]}


def label(fix_class: str) -> str:
    return FIX_CLASSES.get(fix_class, {}).get("label", fix_class)
