"""The controlled vocabulary: one canonical term and the spellings that mean it."""
import re

INDICATIONS = {
    "Obesity": ["obesity", "chronic weight management", "weight loss"],
    "Non-small cell lung cancer": ["non-small cell lung cancer", "non-small-cell lung cancer", "NSCLC"],
    "Ulcerative colitis": ["ulcerative colitis", "UC"],
}
TARGETS = {
    "GLP-1 receptor": ["GLP-1 receptor", "GLP-1R", "GLP-1"],
    "GIP/GLP-1 dual": ["GIP/GLP-1", "dual GIP and GLP-1"],
    "Amylin receptor": ["amylin receptor", "amylin"],
    "KRAS G12C": ["KRAS G12C", "KRASG12C"],
    "EGFR exon 20": ["EGFR exon 20"],
    "TL1A": ["TL1A"],
    "IL-23": ["IL-23", "interleukin-23"],
}
PHASES = ["Preclinical", "Phase 1", "Phase 2", "Phase 3", "Filed"]
PHASE_PATTERNS = [
    (4, r"\b(submitted (a |an )?(marketing )?application|filed for approval|under regulatory review)\b|^filed$"),
    (3, r"\bphase\s*(3|III|2/3|II/III)\b"),
    (2, r"\bphase\s*(2|II|1/2|I/II|1b/2a?)\b"),
    (1, r"\b(phase\s*(1[ab]?|I)\b|first-in-human)"),
    (0, r"\b(preclinical|IND-enabling)\b"),
]


def spelled(term: str, text: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(term)}(?![\w])", text, 0 if term.isupper() else re.I) is not None


def find(table: dict[str, list[str]], text: str) -> list[str]:
    """Canonical terms named in the text, most specific spelling first."""
    hits, taken = [], text
    for spelling, canon in sorted(((s, c) for c, ss in table.items() for s in ss), key=lambda p: -len(p[0])):
        if spelled(spelling, taken):
            taken = re.sub(re.escape(spelling), " ", taken, flags=re.I)
            if canon not in hits:
                hits.append(canon)
    return hits


def canonical(table: dict[str, list[str]], value: str) -> str:
    low = value.strip().lower()
    return next((c for c, ss in table.items() if low == c.lower() or low in (s.lower() for s in ss)), "")


def phases(text: str) -> list[int]:
    return [rank for rank, pattern in PHASE_PATTERNS if re.search(pattern, text, re.I)]
