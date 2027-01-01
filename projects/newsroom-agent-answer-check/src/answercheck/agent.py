"""The reporter's agent: its instructions, its sources and the three fixes, as a Microsoft 365 Copilot manifest."""

SCHEMA_URL = "https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.9/schema.json"
FOLDER_URL = "https://lantern.example.com/sites/newsroom/Shared%20Documents/pell-harbor"

OPENING = (
    "You are Ask the Lantern. You answer questions about the town of Pell Harbor for our newsroom and readers, "
    "using our coverage. Answer in one to three short sentences."
)
AS_BUILT = (
    "Always give a direct answer. People want an answer, not a shrug, so give your best answer and add a helpful "
    "detail or some background."
)
ONLY_SOURCES = (
    "Use only what the sources say. If no source answers the question, reply only: Our archive does not say. "
    "Add nothing from memory and no guesses."
)
CORRECTED = (
    "When a later story corrects or updates an earlier one, use the later version. Never repeat the old figure "
    "or the old plan as if it still stood."
)

FIXES = {
    "only_sources": "Use only our sources, and say so when there is none",
    "corrected": "Prefer the corrected version of a story",
    "folder": "Search only this newsroom's folder, not everything",
}
ORDER = tuple(FIXES)


def key(fixes):
    """A stable name for one combination, e.g. "only_sources+folder" or "as_built"."""
    return "+".join(f for f in ORDER if f in fixes) or "as_built"


def all_keys():
    combos = [[f for i, f in enumerate(ORDER) if mask >> i & 1] for mask in range(2 ** len(ORDER))]
    return {key(c): c for c in combos}


def instructions(fixes):
    parts = [OPENING, ONLY_SOURCES if "only_sources" in fixes else AS_BUILT]
    if "corrected" in fixes:
        parts.append(CORRECTED)
    return "\n".join(parts)


def folders(fixes):
    return ("newsroom",) if "folder" in fixes else ("newsroom", "shared")


def manifest(fixes):
    search = {"name": "OneDriveAndSharePoint"}
    if "folder" in fixes:
        search["items_by_url"] = [{"url": FOLDER_URL}]
    return {
        "$schema": SCHEMA_URL,
        "version": "v1.9",
        "name": "Ask the Lantern",
        "description": "Answers questions about Pell Harbor from the newsroom's articles and public records.",
        "instructions": instructions(fixes),
        "capabilities": [search],
    }
