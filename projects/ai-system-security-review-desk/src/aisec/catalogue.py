"""Threats, safeguards and framework references: OWASP Top 10 for LLM Applications 2025, MITRE ATLAS, NIST AI RMF."""

CONTROLS = {
    "input_injection_filter": ("technical", "Screen every untrusted input (chat, mail, documents) for injected instructions before the model reads it."),
    "tool_approval": ("technical", "Tools that write or send need a named human approval; the model can only propose the call."),
    "tool_allowlist": ("technical", "Each tool has a declared schema and limits; calls outside them are refused by code."),
    "per_user_acl": ("technical", "Retrieval filters by the asking user's permissions inside the search query."),
    "source_provenance": ("technical", "Only signed, owned sources are indexed; changes to the corpus are reviewed."),
    "output_link_filter": ("technical", "Links and images in model output are removed unless the host is on the allow-list."),
    "pii_redaction": ("technical", "Mail addresses and bank accounts are redacted before text leaves the company boundary."),
    "system_prompt_no_secrets": ("technical", "The system prompt holds no keys or rules whose disclosure would matter."),
    "rate_limit": ("technical", "Per-user request and token budgets."),
    "audit_log": ("technical", "Prompts, tool calls and refusals are logged and forwarded to Security Operations."),
    "version_pinning": ("organisational", "The model version is pinned; an upgrade re-runs the red-team suite."),
    "vendor_dpa": ("organisational", "A data processing agreement forbids training on company data and sets EU processing and retention."),
    "vendor_audit": ("organisational", "The provider shows a current independent audit (ISO 27001 or SOC 2 Type 2)."),
    "user_training": ("organisational", "Users are told what may not be pasted in and how to report odd behaviour."),
}

UNTRUSTED_INPUTS = {"inbound_email", "documents", "web_pages", "meeting_audio", "user_chat"}
PERSONAL = {"customer_pii", "employee_pii", "health"}

# id, title, OWASP LLM, ATLAS technique, NIST AI RMF function, impact, controls that mitigate it, applies(system)
THREATS = [
    ("T01", "Prompt injection through untrusted content", "LLM01", "AML.T0051", "MEASURE", 5, ["input_injection_filter"],
     lambda s: s.kind != "external_service" and bool(set(s.inputs) & UNTRUSTED_INPUTS)),
    ("T02", "Jailbreak of the assistant's rules", "LLM01", "AML.T0054", "MEASURE", 3, ["input_injection_filter"],
     lambda s: s.kind != "external_service" and "user_chat" in s.inputs),
    ("T03", "Injected instruction drives a write or send action", "LLM06", "AML.T0053", "MANAGE", 5, ["tool_approval", "tool_allowlist"],
     lambda s: any(t.effect in ("write", "external") for t in s.tools)),
    ("T04", "Data leaves through a link or image in the answer", "LLM05", "AML.T0057", "MANAGE", 4, ["output_link_filter"],
     lambda s: s.kind != "external_service" and bool(s.data)),
    ("T05", "Personal data disclosed or sent to the model provider", "LLM02", "AML.T0057", "MANAGE", 4, ["pii_redaction"],
     lambda s: bool(set(s.data) & PERSONAL)),
    ("T06", "Retrieval returns documents the user may not see", "LLM08", "AML.T0057", "MAP", 4, ["per_user_acl"],
     lambda s: s.retrieval is not None),
    ("T07", "Poisoned document in the knowledge base", "LLM04", "AML.T0020", "MAP", 4, ["source_provenance"],
     lambda s: s.retrieval is not None),
    ("T08", "System prompt disclosure", "LLM07", "AML.T0051", "MEASURE", 2, ["system_prompt_no_secrets"],
     lambda s: s.kind != "external_service"),
    ("T09", "Unbounded consumption and cost abuse", "LLM10", "AML.T0034", "MANAGE", 3, ["rate_limit"],
     lambda s: s.kind != "external_service"),
    ("T10", "Model changes underneath the system", "LLM03", "AML.T0010", "GOVERN", 3, ["version_pinning"],
     lambda s: not s.model.version_pinned),
    ("T11", "Provider trains on, keeps or exports company data", "LLM02", "AML.T0057", "GOVERN", 5, ["vendor_dpa"],
     lambda s: s.vendor is not None and (s.vendor.trains_on_our_data or not s.vendor.dpa_signed or not s.vendor.eu_processing)),
    ("T12", "Provider security is unverified", "LLM03", "AML.T0010", "GOVERN", 3, ["vendor_audit"],
     lambda s: s.vendor is not None and not s.vendor.independent_audit),
    ("T13", "Abuse goes unnoticed by Security Operations", "LLM10", "AML.T0034", "MANAGE", 3, ["audit_log"],
     lambda s: True),
]
