"""One wording for every setting, used by the screen and by the note."""

KNOB = {
    "pieces": "How documents are cut",
    "search": "Search",
    "glossary": "Customer glossary",
    "rerank": "Rerank the shortlist",
    "permission": "Permission filter",
    "versions": "Old versions",
    "passages": "Passages in the prompt",
    "refuse": "Decline when the match is weak",
}
OPTION = {
    "pieces": {"fixed": "Every 60 words", "overlap": "60 words, 20 repeated", "sections": "By section, tables whole"},
    "search": {"vector": "Vectors", "keyword": "Keywords", "both": "Vectors and keywords"},
    "glossary": {"off": "Off", "on": "On"},
    "rerank": {"off": "Off", "on": "On"},
    "permission": {"off": "None", "after": "After search", "before": "Inside the search"},
    "versions": {"all": "Searched too", "current": "Left out"},
    "passages": {"3": "3", "5": "5", "8": "8"},
    "refuse": {"off": "Never", "lenient": "Under 45% covered", "strict": "Under 60% covered"},
}


def change(knob: str, option) -> str:
    return f"{KNOB[knob]}: {OPTION[knob][str(option)]}"
