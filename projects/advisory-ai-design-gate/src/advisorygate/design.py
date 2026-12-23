"""Which approach fits each step of an advisory workflow."""

SOFTWARE = "Traditional software"
RULES = "Deterministic automation"
PLATFORM = "Platform-native AI"
LLM = "LLM with human review"
LLM_ALONE = "LLM, spot-checked"

TRAITS = ("free_text", "exact", "client_facing", "platform", "moves_data")


def _step(name, *traits):
    return {"name": name, **{t: t in traits for t in TRAITS}}


WORKFLOWS = {
    "Annual client review": [
        _step("Pull balances and holdings from the custodian", "exact", "moves_data"),
        _step("Compare holdings with the target allocation", "exact"),
        _step("Summarise meeting notes and client emails", "free_text"),
        _step("File the meeting recording against the client", "free_text", "platform"),
        _step("Draft the review letter", "free_text", "client_facing"),
    ],
    "Account transfer paperwork": [
        _step("Read the outgoing firm's statement", "free_text", "platform"),
        _step("Match account titles and registration types", "exact"),
        _step("Send the transfer request to the custodian", "exact", "moves_data"),
        _step("Explain a rejected transfer to the client", "free_text", "client_facing"),
    ],
    "Trade proposal check": [
        _step("Check the proposal against the risk profile", "exact"),
        _step("Read side restrictions written in old notes", "free_text", "exact"),
        _step("Create the order in the trading system", "exact", "moves_data"),
        _step("Write the rationale the client will read", "free_text", "client_facing"),
    ],
}


def recommend(step: dict) -> dict:
    free, exact, client = step["free_text"], step["exact"], step["client_facing"]
    if step["moves_data"] and not free:
        choice, why = SOFTWARE, "Records move between systems unchanged. An API integration can be tested end to end."
    elif not free:
        choice, why = RULES, "The inputs are structured, so a written rule gives the same answer every time."
    elif exact:
        choice, why = LLM, "The text needs a model to read it, but the answer must be exact, so a person confirms it."
    elif client:
        choice, why = LLM, "The client reads the result, so a person approves it before it leaves."
    elif step["platform"]:
        choice, why = PLATFORM, "The platform already holding the data does this. Building it again adds upkeep."
    else:
        choice, why = LLM_ALONE, "Unstructured input, internal use, and a mistake is cheap to catch."
    return {"choice": choice, "why": why, "human_review": choice == LLM}
