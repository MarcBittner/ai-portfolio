from .model import Discovery

QUESTIONS = {
    "protocols": "Which protocols do the applications use today: NFS, SMB, S3? Which must stay unchanged?",
    "capacity_tb": "How much data is in scope now, measured on the source, not estimated from purchased capacity?",
    "growth_pct": "How fast has it grown over the last two years, and what changes that?",
    "hot_pct": "What share was read in the last 90 days? (Run a file-age scan before quoting a tier.)",
    "read_gbps": "What sustained read throughput does the busiest job need, and when does it run?",
    "daily_change_tb": "How much changes per day? This sizes replication and backup windows.",
    "sites": "Which sites read or write the same data, and do any write the same files at once?",
    "link_gbps": "What bandwidth exists between sites and to the cloud region, and how much of it is free?",
    "rpo_hours": "How much work can be lost after a site failure or ransomware event?",
    "rto_hours": "How long can the application be down, and who signs for that number?",
    "restore_tb": "What must be restored first, and how large is it?",
    "retention_years": "Which records must be kept, for how long, and can anyone delete them early?",
    "budget_owner": "Who owns the budget?",
    "decision_date": "What date does a decision have to be made, and what forces it?",
}

COSELL = {
    "aws": ("AWS", "Register the opportunity in APN Customer Engagements and bring in the AWS storage specialist; ask about ISV Accelerate and a Marketplace private offer against committed spend."),
    "azure": ("Azure", "Share the deal in Partner Center for IP co-sell; check whether a Marketplace purchase counts toward the customer's consumption commitment."),
    "gcp": ("Google Cloud", "Register with Partner Advantage and bring in the Google Cloud storage specialist; check Marketplace eligibility against committed spend."),
    "oci": ("Oracle Cloud", "Engage the Oracle field team and check whether the purchase can draw on Universal Credits."),
}

BUYERS = {
    "file_services": ["Storage administrators", "Application owners (users of the shares)", "Identity team (AD/LDAP)"],
    "backup_archive": ["Backup administrators", "Security and compliance", "Storage administrators"],
    "analytics": ["Data platform architects", "Application owners", "Cloud infrastructure team"],
    "ai_ml": ["ML platform team", "Research or data science leads", "Infrastructure architects"],
}


def qualify(d: Discovery) -> dict:
    missing = [k for k in QUESTIONS if getattr(d, k) in (None, "", [])]
    score = round(100 * (len(QUESTIONS) - len(missing)) / len(QUESTIONS))
    blocking = [k for k in ("capacity_tb", "protocols", "hot_pct", "rpo_hours", "rto_hours", "budget_owner") if k in missing]
    stage = "qualified" if not missing else "discovery incomplete" if blocking else "qualified with open questions"
    cloud, motion = COSELL[d.cloud]
    return {"score": score, "stage": stage, "blocking": blocking, "questions": [{"field": k, "ask": QUESTIONS[k]} for k in missing],
            "cosell": {"cloud": cloud, "motion": motion}, "stakeholders": BUYERS[d.workload]}
