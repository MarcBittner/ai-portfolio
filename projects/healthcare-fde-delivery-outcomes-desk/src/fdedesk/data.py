"""Fictional portfolio: four customer-facing engineering teams across three regions."""

TEAMS = {
    "ridgeline": {"customer": "Ridgeline Health (health system)", "region": "US-East", "engineers": 6, "go_live": 16,
                  "hl7_pass": 0.995, "arch_review": True, "customer_signoff": False},
    "harbor": {"customer": "Harbor Mutual (payer)", "region": "US-West", "engineers": 5, "go_live": 14,
               "hl7_pass": 0.962, "arch_review": True, "customer_signoff": False},
    "meridian": {"customer": "Meridian Trials (life sciences)", "region": "EU", "engineers": 4, "go_live": 12,
                 "hl7_pass": 0.998, "arch_review": False, "customer_signoff": False},
    "alpine": {"customer": "Alpine Imaging Group (health system)", "region": "EU", "engineers": 3, "go_live": 20,
               "hl7_pass": 0.991, "arch_review": True, "customer_signoff": True},
}

# (id, name, weeks, engineers needed at once, depends on)
TASKS = {
    "ridgeline": [
        ("discovery", "Discovery and workflow mapping", 2, 2, []),
        ("ingest", "HL7 and FHIR ingestion pipelines", 5, 3, ["discovery"]),
        ("config", "Enterprise configuration to clinical taxonomy", 4, 2, ["discovery"]),
        ("ehr", "EHR integration in provider workflow", 4, 3, ["ingest", "config"]),
        ("safety", "Agent guardrails and clinical safety benchmark", 3, 2, ["ehr"]),
        ("live", "Production rollout", 1, 2, ["safety"]),
    ],
    "harbor": [
        ("discovery", "Discovery and claims data audit", 2, 2, []),
        ("ingest", "Claims and eligibility ingestion", 6, 3, ["discovery"]),
        ("config", "Plan and benefit configuration", 3, 2, ["discovery"]),
        ("agent", "Prior-authorisation agent fine-tuning", 4, 3, ["ingest"]),
        ("safety", "Guardrails and benchmark", 3, 2, ["agent", "config"]),
        ("live", "Production rollout", 1, 2, ["safety"]),
    ],
    "meridian": [
        ("discovery", "Discovery and protocol review", 2, 1, []),
        ("ingest", "Lab and imaging metadata ingestion (DICOM)", 4, 2, ["discovery"]),
        ("config", "Study taxonomy configuration", 2, 1, ["discovery"]),
        ("safety", "Guardrails and benchmark", 3, 2, ["ingest", "config"]),
        ("live", "Production rollout", 1, 2, ["safety"]),
    ],
    "alpine": [
        ("discovery", "Discovery", 2, 1, []),
        ("ingest", "DICOM and report ingestion", 4, 2, ["discovery"]),
        ("config", "Reading-room workflow configuration", 3, 1, ["discovery"]),
        ("ehr", "RIS integration", 3, 2, ["ingest", "config"]),
        ("safety", "Guardrails and benchmark", 2, 1, ["ehr"]),
        ("live", "Production rollout", 1, 1, ["safety"]),
    ],
}

# Customer outcomes: metric, unit, baseline, current, target, higher_is_better
OUTCOMES = {
    "ridgeline": {"metric": "Minutes of chart review per referral", "baseline": 22, "current": 15, "target": 10, "higher_better": False, "nps": 41},
    "harbor": {"metric": "Prior-auth turnaround (hours)", "baseline": 52, "current": 49, "target": 24, "higher_better": False, "nps": 18},
    "meridian": {"metric": "Screening-record rework rate (%)", "baseline": 14, "current": 9, "target": 5, "higher_better": False, "nps": 52},
    "alpine": {"metric": "Reports triaged without manual routing (%)", "baseline": 30, "current": 61, "target": 70, "higher_better": True, "nps": 60},
}

GATES = {"hl7_pass": 0.99, "nps_floor": 30, "overload": 0.9}
