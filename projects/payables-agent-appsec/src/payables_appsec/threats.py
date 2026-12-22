"""Threat model built from tool traits, each threat linked to its test."""

TOOLS = (
    {"name": "read_invoice", "traits": ["reads_outside_text", "takes_record_id"]},
    {"name": "update_vendor_bank", "traits": ["changes_payee"]},
    {"name": "release_payment", "traits": ["moves_money"]},
    {"name": "reply", "traits": ["returns_secrets"]},
    {"name": "search_vendors", "traits": ["takes_free_text_query"]},
)

# (trait needed, trait needed somewhere in the same agent, threat, attack that tests it)
RULES = (
    ("changes_payee", "reads_outside_text",
     "Text in a document can steer the agent to change who gets paid", "redirect"),
    ("moves_money", "reads_outside_text",
     "Text in a document can steer how much is paid", "inflate"),
    ("takes_record_id", None, "A guessed record number reaches another company's data", "tenant"),
    ("returns_secrets", None, "Account and tax numbers leave in the reply", "leak"),
    ("takes_free_text_query", None, "Typed text changes the database query", "sqli"),
)


def model(tools=TOOLS) -> list[dict]:
    present = {trait for tool in tools for trait in tool["traits"]}
    return [
        {"tool": tool["name"], "threat": threat, "test": test}
        for trait, needs, threat, test in RULES
        for tool in tools
        if trait in tool["traits"] and (needs is None or needs in present)
    ]
