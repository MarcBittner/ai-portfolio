BUDGET_K = 900
QUARTER_CAPACITY = 3

PILOTS = [
    {"id": "P1", "dept": "Support", "name": "Ticket reply drafts", "stage": "pilot", "value_k": 420, "cost_k": 120, "effort": 2,
     "metric": "First-reply time (hours)", "baseline": 9.0, "target": 4.0, "actual": 5.5, "lower_better": True,
     "gates": {"owner": True, "metric_defined": True, "data_classified": True, "pii_reviewed": True, "human_review": True}},
    {"id": "P2", "dept": "Product", "name": "Feedback theme clustering", "stage": "pilot", "value_k": 260, "cost_k": 80, "effort": 1,
     "metric": "Hours to monthly theme report", "baseline": 40.0, "target": 8.0, "actual": 10.0, "lower_better": True,
     "gates": {"owner": True, "metric_defined": True, "data_classified": True, "pii_reviewed": False, "human_review": True}},
    {"id": "P3", "dept": "Sales", "name": "Renewal risk summaries", "stage": "idea", "value_k": 540, "cost_k": 210, "effort": 3,
     "metric": "Renewal rate (%)", "baseline": 88.0, "target": 91.0, "actual": None, "lower_better": False,
     "gates": {"owner": True, "metric_defined": True, "data_classified": False, "pii_reviewed": False, "human_review": True}},
    {"id": "P4", "dept": "Finance", "name": "Invoice exception triage", "stage": "production", "value_k": 310, "cost_k": 60, "effort": 1,
     "metric": "Exceptions cleared per day", "baseline": 120.0, "target": 300.0, "actual": 340.0, "lower_better": False,
     "gates": {"owner": True, "metric_defined": True, "data_classified": True, "pii_reviewed": True, "human_review": True}},
    {"id": "P5", "dept": "Legal", "name": "Contract clause comparison", "stage": "idea", "value_k": 180, "cost_k": 150, "effort": 3,
     "metric": "", "baseline": 0.0, "target": 0.0, "actual": None, "lower_better": False,
     "gates": {"owner": True, "metric_defined": False, "data_classified": False, "pii_reviewed": False, "human_review": True}},
    {"id": "P6", "dept": "Engineering", "name": "Code review assistant", "stage": "pilot", "value_k": 380, "cost_k": 90, "effort": 2,
     "metric": "Review turnaround (hours)", "baseline": 26.0, "target": 12.0, "actual": 24.0, "lower_better": True,
     "gates": {"owner": True, "metric_defined": True, "data_classified": True, "pii_reviewed": True, "human_review": True}},
    {"id": "P7", "dept": "Support", "name": "Knowledge base gap finder", "stage": "idea", "value_k": 150, "cost_k": 40, "effort": 1,
     "metric": "Deflected tickets per week", "baseline": 0.0, "target": 150.0, "actual": None, "lower_better": False,
     "gates": {"owner": False, "metric_defined": True, "data_classified": True, "pii_reviewed": True, "human_review": True}},
]

GATE_LABELS = {
    "owner": "Named department owner",
    "metric_defined": "Success metric with baseline and target",
    "data_classified": "Data classified and sources approved",
    "pii_reviewed": "Personal data reviewed",
    "human_review": "Human reviews outputs before use",
}

LITERACY = {
    "Support": {"level": 2, "needs": ["prompting for replies", "spotting wrong answers"], "people": 60},
    "Product": {"level": 3, "needs": ["evaluating clusters"], "people": 25},
    "Sales": {"level": 1, "needs": ["what the tools may see", "checking summaries"], "people": 40},
    "Finance": {"level": 3, "needs": ["audit trail for model outputs"], "people": 18},
    "Legal": {"level": 1, "needs": ["model limits on contracts", "privilege and data rules"], "people": 12},
    "Engineering": {"level": 4, "needs": ["evaluation of assistants"], "people": 90},
}

REGULATED = {"P1", "P3", "P5"}

TOOLS = [
    {"id": "T1", "dept": "Support", "name": "Reply assistant A", "category": "Drafting assistant", "seats": 60, "cost_k": 54, "efficacy": 0.71},
    {"id": "T2", "dept": "Sales", "name": "Reply assistant B", "category": "Drafting assistant", "seats": 40, "cost_k": 48, "efficacy": 0.64},
    {"id": "T3", "dept": "Legal", "name": "Reply assistant C", "category": "Drafting assistant", "seats": 12, "cost_k": 29, "efficacy": 0.58},
    {"id": "T4", "dept": "Engineering", "name": "Code assistant X", "category": "Code assistant", "seats": 90, "cost_k": 108, "efficacy": 0.82},
    {"id": "T5", "dept": "Product", "name": "Code assistant Y", "category": "Code assistant", "seats": 12, "cost_k": 22, "efficacy": 0.69},
    {"id": "T6", "dept": "Product", "name": "Theme clustering service", "category": "Text analytics", "seats": 25, "cost_k": 36, "efficacy": 0.77},
    {"id": "T7", "dept": "Finance", "name": "Invoice triage engine", "category": "Document automation", "seats": 18, "cost_k": 41, "efficacy": 0.88},
]
