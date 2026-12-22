"""Shared engineering standards, checked per change and across teams that work independently."""

FIELDS = {
    "model_access": {"label": "Calls a language model", "options": {
        "none": "No", "gateway": "Through the shared gateway", "direct": "Vendor SDK directly"}},
    "health_data": {"label": "Member health data", "options": {
        "none": "None", "protected": "Protected store", "app_db": "Team's own tables"}},
    "money": {"label": "Money amounts", "options": {
        "none": "None", "cents": "Whole cents", "float": "Floating point"}},
    "audit_event": {"label": "Writes an audit event", "options": {"yes": "Yes", "no": "No"}},
    "admin_access": {"label": "Admin screen sign-in", "options": {
        "none": "No admin screen", "sso_mfa": "Single sign-on with MFA", "password": "Its own password"}},
    "policy_key": {"label": "Identifies a policy by", "options": {
        "none": "Does not", "policy_number": "Policy number", "row_id": "Its own row id"}},
}

STANDARDS = [
    ("model_access", "direct", "Model calls go through the gateway", "NYDFS 500.6 audit trail",
     "Route the call through the gateway so prompts and replies are logged and redacted."),
    ("health_data", "app_db", "Health data stays in the protected store", "HIPAA 164.312",
     "Keep a reference in your tables and read the record from the protected store."),
    ("money", "float", "Money is whole cents", "SOC 2 processing integrity",
     "Store integer cents and format at the edge."),
    ("audit_event", "no", "Every state change writes an audit event", "SOC 2 CC7.2",
     "Emit the shared audit event in the same transaction."),
    ("admin_access", "password", "Admin screens use single sign-on with MFA", "NYDFS 500.12",
     "Put the screen behind the company sign-on."),
]

CHANGES = [
    {"team": "Broker quote", "title": "Instant quote API for brokers", "model_access": "none", "health_data": "none",
     "money": "cents", "audit_event": "yes", "admin_access": "none", "policy_key": "policy_number"},
    {"team": "Claims intake", "title": "Summarise the first notice of loss", "model_access": "direct",
     "health_data": "app_db", "money": "none", "audit_event": "yes", "admin_access": "none",
     "policy_key": "row_id"},
    {"team": "Policy admin", "title": "Mid-term endorsement and premium change", "model_access": "none",
     "health_data": "none", "money": "cents", "audit_event": "yes", "admin_access": "sso_mfa",
     "policy_key": "policy_number"},
    {"team": "Underwriter assistant", "title": "Suggested premium on the referral screen", "model_access": "gateway",
     "health_data": "none", "money": "float", "audit_event": "no", "admin_access": "none",
     "policy_key": "policy_number"},
]


class BadChange(ValueError):
    pass


def check_change(change: object) -> dict:
    if not isinstance(change, dict):
        raise BadChange("a change is an object")
    for key, spec in FIELDS.items():
        if change.get(key) not in spec["options"]:
            raise BadChange(f"{key} must be one of {', '.join(spec['options'])}")
    return change


def findings(change: dict) -> list[dict]:
    return [{"standard": name, "control": control, "fix": fix}
            for key, bad, name, control, fix in STANDARDS if change[key] == bad]


def conflicts(changes: list[dict]) -> list[str]:
    """Two teams that each look fine alone can still disagree with each other."""
    out = []
    for key, label in (("policy_key", "identify a policy differently"), ("money", "store money differently")):
        groups: dict[str, list[str]] = {}
        for c in changes:
            if c[key] != "none":
                groups.setdefault(c[key], []).append(c["team"])
        if len(groups) > 1:
            sides = "; ".join(f"{', '.join(teams)}: {FIELDS[key]['options'][value].lower()}"
                              for value, teams in groups.items())
            out.append(f"Teams {label}. {sides}.")
    return out


def review(changes: list[dict]) -> dict:
    rows = [{**c, "findings": findings(c)} for c in changes]
    return {"changes": rows, "blocked": sum(bool(r["findings"]) for r in rows), "conflicts": conflicts(changes)}
