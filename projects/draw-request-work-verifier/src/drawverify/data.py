"""Synthetic loan, budget and three draw scenarios. All money is integer cents."""

RETAINAGE_PCT = 10
STALE_DAYS = 14
TOLERANCE_PTS = 5

LOAN = {
    "id": "L-2041",
    "name": "Riverside Flats, 24-unit multifamily",
    "lines": [
        {"id": "SITE", "name": "Site work", "keywords": ["site work", "grading", "sitework", "paving"], "scheduled": 18_000_000, "prior_pct": 100},
        {"id": "FDN", "name": "Foundations", "keywords": ["foundation", "footing", "slab"], "scheduled": 24_000_000, "prior_pct": 100},
        {"id": "FRM", "name": "Framing", "keywords": ["framing", "framed", "sheathing"], "scheduled": 42_000_000, "prior_pct": 60},
        {"id": "ROOF", "name": "Roofing", "keywords": ["roof", "roofing", "shingle"], "scheduled": 15_000_000, "prior_pct": 20},
        {"id": "MEP", "name": "MEP rough-in", "keywords": ["mep", "plumbing", "electrical", "hvac", "rough-in"], "scheduled": 38_000_000, "prior_pct": 40},
        {"id": "DRY", "name": "Drywall", "keywords": ["drywall", "taping", "sheetrock"], "scheduled": 21_000_000, "prior_pct": 0},
        {"id": "EXT", "name": "Exterior finishes", "keywords": ["siding", "exterior", "stucco"], "scheduled": 16_000_000, "prior_pct": 0},
        {"id": "INT", "name": "Interior finishes", "keywords": ["interior finish", "flooring", "cabinet", "paint"], "scheduled": 26_000_000, "prior_pct": 0},
    ],
}

SCENARIOS = {
    "clean": {
        "title": "Clean draw",
        "blurb": "Every claim matches an explicit statement in the inspection. Expect APPROVE.",
        "request_date": "2026-11-20",
        "lien_waiver_signed": True,
        "claimed": {"SITE": 100, "FDN": 100, "FRM": 85, "ROOF": 50, "MEP": 60, "DRY": 0, "EXT": 0, "INT": 0},
        "report": (
            "Inspection date: 2026-11-18\n"
            "Site work: 100% complete.\n"
            "Foundations complete, slab cured.\n"
            "Framing: 85% complete, third floor sheathing remaining.\n"
            "Roofing: 50% complete.\n"
            "MEP rough-in: 60% complete, plumbing ahead of electrical.\n"
            "Drywall not started.\n"
        ),
    },
    "overclaim": {
        "title": "Overclaimed draw",
        "blurb": "Framing is claimed past the field report, roofing has no evidence, MEP goes backwards, the inspection is old and the lien waiver is unsigned.",
        "request_date": "2026-11-20",
        "lien_waiver_signed": False,
        "claimed": {"SITE": 100, "FDN": 100, "FRM": 90, "ROOF": 60, "MEP": 35, "DRY": 10, "EXT": 0, "INT": 0},
        "report": (
            "Inspection date: 2026-10-30\n"
            "Site work: 100% complete.\n"
            "Foundations complete.\n"
            "Framing: 70% complete.\n"
            "MEP rough-in: 40% complete.\n"
            "Drywall: 0% - not started.\n"
        ),
    },
    "prose": {
        "title": "Prose field report",
        "blurb": "No percentages: fractions and complete are read by rules, vague wording ('about half', 'just started') is bucketed by the model from a fixed list.",
        "request_date": "2026-11-20",
        "lien_waiver_signed": True,
        "claimed": {"SITE": 100, "FDN": 100, "FRM": 75, "ROOF": 50, "MEP": 55, "DRY": 20, "EXT": 0, "INT": 0},
        "report": (
            "Inspection date: 2026-11-17\n"
            "Site work is complete and paving is done.\n"
            "Foundations complete.\n"
            "Framing finished on 3 of 4 buildings.\n"
            "The roof is about half done on the north side and the south side is still bare.\n"
            "Plumbing and electrical rough-in is mostly done, inspectors passed it.\n"
            "Drywall crews have just started hanging board in building A.\n"
        ),
    },
}

BUCKETS = [0, 10, 25, 50, 75, 90, 100]
