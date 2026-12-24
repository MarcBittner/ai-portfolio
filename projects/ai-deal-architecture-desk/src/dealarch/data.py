"""Invented accounts and an invented capability sheet for a commercial revenue AI platform."""

# status: meets | configure | customer (the customer's own control) | gap | confirm (ask product first)
CAPABILITIES = {
    "residency": {
        "label": "Data residency",
        "pattern": r"\b(residen\w*|stay(s)? in|hosted in|eu only|in the eu|in region|sovereign\w*)\b",
        "status": "configure",
        "answer": "An EU storage region can be chosen at provisioning. Model processing region must be confirmed in writing.",
        "test": "Load 50 test calls, then check storage and model request logs show the agreed region only.",
        "severity": "High",
    },
    "identity": {
        "label": "Identity and access",
        "pattern": r"\b(sso|saml|okta|entra|scim|single sign|role.based|least privilege|deprovision\w*)\b",
        "status": "meets",
        "answer": "SAML single sign-on and SCIM provisioning. Roles limit who sees which calls and deals.",
        "test": "Remove a user in the identity provider and confirm access ends, including agent tokens.",
        "severity": "High",
    },
    "agent_permissions": {
        "label": "Agent permissions",
        "pattern": r"\bagents?\b.*\b(permission\w*|scope\w*|access|allowed|only|cannot|can not|never|write)\b|\bmcp\b",
        "status": "configure",
        "answer": "Each MCP client gets its own scopes. Start read-only, then add writes one tool at a time.",
        "test": "Call every tool with a read-only agent and confirm each write is refused and logged.",
        "severity": "High",
    },
    "human_approval": {
        "label": "Human in the loop",
        "pattern": r"\b(approv\w*|sign.?off|human|review(ed|s)? before|before (it|anything) (is )?sen[dt])\b",
        "status": "configure",
        "answer": "Outbound email and CRM writes can be held until the account owner approves them.",
        "test": "Ask an agent to send a follow-up and confirm nothing leaves until a named person approves.",
        "severity": "High",
    },
    "audit": {
        "label": "Audit and observability",
        "pattern": r"\b(audit\w*|log(s|ged|ging)?|siem|splunk|trace\w*|who did)\b",
        "status": "customer",
        "answer": "Activity is logged. Streaming it to the customer's SIEM is an integration the customer owns.",
        "test": "Run ten agent actions and find each one in the SIEM with user, tool, record and time.",
        "severity": "Medium",
    },
    "training": {
        "label": "Model training on customer data",
        "pattern": r"\b(train\w* (on|with)|(not|never) (be )?used to train|retention|retain\w*|delet\w*|purge)\b",
        "status": "confirm",
        "answer": "Retention periods are configurable. Get the no-training term for every model provider into the contract.",
        "test": "Delete a test account's data and obtain written confirmation from each model sub-processor.",
        "severity": "High",
    },
    "consent": {
        "label": "Recording consent and privacy",
        "pattern": r"\b(consent\w*|record(ed|ing)? calls?|call record\w*|gdpr|works council|redact\w*|pii|phi|hipaa)\b",
        "status": "configure",
        "answer": "Consent notices and redaction rules are set per region. Legal must approve them before recording starts.",
        "test": "Place test calls from each region and check the notice plays and card or health data is redacted.",
        "severity": "High",
    },
    "crm": {
        "label": "CRM integration",
        "pattern": r"\b(salesforce|crm|dynamics|hubspot|opportunit\w*|pipeline|forecast\w*)\b",
        "status": "meets",
        "answer": "Two-way CRM sync with field mapping. Writes follow the CRM's own field permissions.",
        "test": "Sync one sales team for a week and reconcile opportunity fields with the CRM report.",
        "severity": "Medium",
    },
    "assistants": {
        "label": "Company AI assistants",
        "pattern": r"\b(claude|copilot|chatgpt|openai|gemini|vertex|agentforce|our own assistant|enterprise assistant)\b",
        "status": "meets",
        "answer": "Connect the assistant as an MCP client. The platform answers from revenue data; the assistant keeps the chat.",
        "test": "Ask ten real questions from the assistant and check each answer names its source calls.",
        "severity": "Medium",
    },
    "warehouse": {
        "label": "Data platform export",
        "pattern": r"\b(snowflake|databricks|bigquery|warehouse|data lake|lakehouse)\b",
        "status": "customer",
        "answer": "Scheduled API export or webhooks. The customer's data team builds and owns the load job.",
        "test": "Export one month of call metadata and match row counts in the warehouse.",
        "severity": "Low",
    },
    "cost": {
        "label": "Usage and credit cost",
        "pattern": r"\b(credits?|token cost|usage cost|budget|spend|cap(ped)?)\b",
        "status": "configure",
        "answer": "Set a monthly credit cap per team and report usage by use case.",
        "test": "Run the pilot use cases for two weeks and project yearly credits from measured use.",
        "severity": "Medium",
    },
    "custom_model": {
        "label": "Bring your own model",
        "pattern": r"\b(our own model|own llm|bring your own|private model|self.?host\w*|on.?prem\w*)\b",
        "status": "gap",
        "answer": "The platform does not run on a customer-hosted model. State this early.",
        "test": "Get the AI council to accept the vendor model list, or scope the data that stays out.",
        "severity": "High",
    },
}

ACCOUNTS = {
    "bank": {
        "name": "Northbank Mutual (invented bank, 2,400 sellers)",
        "notes": (
            "CIO: Customer data must stay in the EU, including anything a model reads.\n"
            "CISO: Agents get read access only until security signs off. Every action goes to our Splunk.\n"
            "Head of Sales: I want follow-up emails drafted, but a person approves them before anything is sent.\n"
            "Data lead: Deal signals have to land in Snowflake next to product usage.\n"
            "AI council: Our data must never be used to train any model.\n"
            "Architect: Sellers already live in Salesforce and Microsoft Copilot. We will not add another chat window.\n"
            "CTO: We are weighing building this ourselves on our own LLM."
        ),
        "seats": 2400,
        "engineers": 9,
    },
    "medtech": {
        "name": "Halden Care Systems (invented health software firm, 350 sellers)",
        "notes": (
            "Security lead: Calls can contain PHI. We need redaction and HIPAA terms.\n"
            "IT: Okta single sign-on and SCIM, or it does not go in.\n"
            "RevOps: Forecast calls must update the opportunity in Salesforce.\n"
            "CTO: Engineers use Claude. Can it query deals through MCP?\n"
            "Finance: AI credits need a monthly cap."
        ),
        "seats": 350,
        "engineers": 4,
    },
    "maker": {
        "name": "Orrin Industrial (invented manufacturer, 900 sellers)",
        "notes": (
            "Works council: No call is recorded without consent, and managers do not score individuals.\n"
            "IT director: Our CRM is Dynamics. Entra handles identity.\n"
            "Data office: Retention is 12 months, then purge.\n"
            "Head of Sales: Reps lose a day a week to admin. Show me that coming back.\n"
            "Architect: Some plants want everything on-prem."
        ),
        "seats": 900,
        "engineers": 6,
    },
}
