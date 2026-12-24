import re

ENTITIES = {
    "person": ["Dana Whitfield", "Priya Raman", "Marcus Bell", "Elena Sorensen", "Lena Ortiz"],
    "company": ["Northfield", "Calder", "Meridian", "Aster Valve Works"],
    "part": ["HV-40", "O-ring", "mechanical seal", "lot L7"],
    "record": ["NC-311", "litigation hold", "retrofit"],
}


def entities(text: str) -> set[str]:
    return {
        name
        for names in ENTITIES.values()
        for name in names
        if re.search(rf"(?<![\w-]){re.escape(name)}s?(?![\w])", text, re.IGNORECASE)
    }


def kind(name: str) -> str:
    return next(k for k, names in ENTITIES.items() if name in names)
