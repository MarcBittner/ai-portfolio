"""Made-up agency. No real organisation, system or person."""

PLATFORMS = {
    "cloud-ai": "Agency cloud AI service",
    "data-platform": "Agency data and ML platform",
    "vendor-saas": "Vendor's own hosted service",
    "desktop": "Tool run on staff laptops",
}
APPROVED_PLATFORMS = ("cloud-ai", "data-platform")
OFFICES = ["Claims Operations", "Program Integrity", "Beneficiary Services", "Policy and Research", "Information Technology"]
STAGES = ["planned", "pilot", "production"]
CAPABILITIES = {
    "summarise": "Summarising documents",
    "chat": "Answering questions",
    "predict": "Scoring or predicting",
    "extract": "Reading forms and scans",
    "code": "Writing code",
}
DATA = {"public": "Public", "internal": "Internal", "personal": "Personal information", "health": "Health information"}

# Order: id, name, office, stage, capability, platform, data, affects_people, then the controls in CONTROLS order.
CONTROLS = ["human_review", "risk_assessed", "privacy_assessed", "monitored", "owner", "sso", "central_logs", "standard_api"]
_ROWS = [
    ("U01", "Appeal file summaries", "Claims Operations", "pilot", "summarise", "vendor-saas", "health", True, "11000100"),
    ("U02", "Claim anomaly scoring", "Program Integrity", "production", "predict", "data-platform", "health", True, "11101111"),
    ("U03", "Call centre answer helper", "Beneficiary Services", "pilot", "chat", "cloud-ai", "personal", False, "11111111"),
    ("U04", "Public website assistant", "Beneficiary Services", "planned", "chat", "vendor-saas", "public", False, "00000001"),
    ("U05", "Rule comment summaries", "Policy and Research", "production", "summarise", "cloud-ai", "public", False, "11011111"),
    ("U06", "Scanned form intake", "Claims Operations", "production", "extract", "cloud-ai", "personal", False, "11111111"),
    ("U07", "Provider risk ranking", "Program Integrity", "pilot", "predict", "desktop", "personal", True, "10000000"),
    ("U08", "Code assistant for developers", "Information Technology", "pilot", "code", "vendor-saas", "internal", False, "11011100"),
    ("U09", "Case note summaries", "Program Integrity", "planned", "summarise", "data-platform", "health", False, "10101111"),
    ("U10", "Letter drafting for denials", "Claims Operations", "planned", "summarise", "cloud-ai", "health", True, "00001111"),
    ("U11", "Research literature search", "Policy and Research", "pilot", "chat", "desktop", "public", False, "10001000"),
    ("U12", "Help desk ticket routing", "Information Technology", "production", "predict", "data-platform", "internal", False, "11011111"),
]


def seed() -> list[dict]:
    keys = ["id", "name", "office", "stage", "capability", "platform", "data", "affects_people"]
    return [
        {**dict(zip(keys, row[:-1], strict=True)), **{c: bit == "1" for c, bit in zip(CONTROLS, row[-1], strict=True)}}
        for row in _ROWS
    ]
