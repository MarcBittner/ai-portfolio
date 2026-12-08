"""Reviewer configurations the eval compares. Pure data: no behaviour lives here."""

CANDIDATES = {
    "rubric-v1": {
        "description": "Baseline. Structure, cross-reference and clarity checks.",
        "off": ["false_claim"], "off_slices": {},
        "vague_density": 1.0, "max_sentence_words": 40,
    },
    "rubric-v2": {
        "description": "Adds the known-false-claim lexicon; relaxes the vagueness threshold.",
        "off": [], "off_slices": {},
        "vague_density": 3.0, "max_sentence_words": 40,
    },
    "rubric-v3-fast": {
        "description": "Skips cross-reference and completeness checks on plans and runbooks to save time.",
        "off": [],
        "off_slices": {c: ["migration_plan", "runbook"] for c in
                       ("count_mismatch", "duration_mismatch", "undefined_reference",
                        "missing_section")},
        "vague_density": 3.0, "max_sentence_words": 40,
    },
}
BASELINE = "rubric-v1"
