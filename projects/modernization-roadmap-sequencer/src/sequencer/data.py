"""Invented data: a federal services contractor of about 600 people. Costs, effort and gap counts are made up."""

# id, name, platform, cost $k, person-quarters, quarters long, value 1-10, open NIST 800-171 gaps closed, needed for CMMC, depends on
ITEMS = [
    ("id", "Identity baseline: MFA, conditional access, joiner and leaver rules", "Entra ID", 140, 3, 2, 8, 9, True, []),
    ("gcc", "Move mail and files holding controlled information to a GCC High tenant", "Microsoft 365 GCC High", 620, 8, 3, 7, 7, True, ["id"]),
    ("dev", "Managed devices: enrollment, encryption, patch compliance", "Intune", 180, 3, 2, 6, 6, True, ["id"]),
    ("log", "Central audit logs, alerting and incident runbooks", "Azure Government", 260, 4, 2, 6, 8, True, ["id"]),
    ("sp", "SharePoint cleanup: site ownership, labels, retention", "SharePoint", 110, 3, 2, 5, 4, True, ["gcc"]),
    ("bc", "Backup, recovery test and continuity plan", "Azure", 130, 2, 2, 5, 2, True, ["gcc"]),
    ("crm", "Capture pipeline: HubSpot opportunities into bid/no-bid and proposal tasks", "HubSpot, Power Platform", 150, 3, 2, 9, 0, False, []),
    ("fin", "Contract to invoice: award data flows to finance without retyping", "Power Automate, ERP API", 210, 5, 3, 8, 0, False, ["sp"]),
    ("hr", "Onboarding in one request: HR record, accounts, device, training", "Power Apps", 90, 2, 2, 6, 1, False, ["id", "dev"]),
    ("data", "Operating data platform: utilization, pipeline and contract burn", "Azure data services", 340, 6, 2, 8, 0, False, ["crm", "fin"]),
    ("ai", "AI assistant for proposal drafting, with human review and source links", "Azure OpenAI", 190, 4, 2, 9, 0, False, ["sp", "crm"]),
    ("kit", "Reusable offering: the enclave and evidence pack sold to customers", "Reference architecture", 160, 4, 2, 7, 0, False, ["gcc", "log"]),
]
KEYS = ("id", "name", "platform", "cost", "effort", "quarters", "value", "gaps", "cmmc", "needs")
INITIATIVES = [dict(zip(KEYS, row, strict=True)) for row in ITEMS]
BY_ID = {i["id"]: i for i in INITIATIVES}
