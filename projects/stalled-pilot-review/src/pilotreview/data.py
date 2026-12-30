"""Three made-up stalled pilots. No real company, person or number."""

PILOTS = {
    "work-orders": {
        "name": "Work order summaries",
        "company": "Portfolio company A, field services, 600 staff",
        "stuck": "Technicians liked the demo. Six months later it still runs on one laptop.",
        "facts": {
            "volume": 9000, "minutes": 6.0, "rate": 38.0, "review_minutes": 1.5,
            "tokens_in": 3000, "tokens_out": 500, "test_cases": 40, "test_correct": 37,
            "target_pct": 90.0, "run_cost": 1800.0,
            "needs_documents": False, "takes_actions": False, "fixed_format": False,
            "owner": True, "baseline": False, "data_approved": True, "personal_data": True,
            "redaction": False, "human_review": True, "rollback": False, "monitoring": False,
            "spend_cap": False,
        },
    },
    "support-answers": {
        "name": "Support answer drafts",
        "company": "Portfolio company B, business software, 250 staff",
        "stuck": "Passed its tests. Nobody has signed off on going live.",
        "facts": {
            "volume": 7000, "minutes": 9.0, "rate": 34.0, "review_minutes": 2.0,
            "tokens_in": 6000, "tokens_out": 700, "test_cases": 500, "test_correct": 468,
            "target_pct": 90.0, "run_cost": 2200.0,
            "needs_documents": True, "takes_actions": False, "fixed_format": False,
            "owner": True, "baseline": True, "data_approved": True, "personal_data": True,
            "redaction": True, "human_review": True, "rollback": True, "monitoring": True,
            "spend_cap": True,
        },
    },
    "invoice-agent": {
        "name": "Invoice exception agent",
        "company": "Portfolio company C, distribution, 120 staff",
        "stuck": "An agent that posts corrections to the ledger, built for a board meeting.",
        "facts": {
            "volume": 300, "minutes": 8.0, "rate": 36.0, "review_minutes": 4.0,
            "tokens_in": 12000, "tokens_out": 1500, "test_cases": 25, "test_correct": 19,
            "target_pct": 98.0, "run_cost": 2500.0,
            "needs_documents": False, "takes_actions": True, "fixed_format": True,
            "owner": False, "baseline": False, "data_approved": False, "personal_data": False,
            "redaction": False, "human_review": False, "rollback": False, "monitoring": False,
            "spend_cap": False,
        },
    },
}

# Assumed list prices per million tokens, not any vendor's quote.
PRICE_IN, PRICE_OUT = 3.0, 15.0

CLOUDS = {
    "azure": {"label": "Azure AI", "model": "Azure OpenAI deployment", "search": "Azure AI Search",
              "guard": "Azure AI Content Safety", "logs": "Azure Monitor"},
    "aws": {"label": "AWS Bedrock", "model": "Bedrock model endpoint", "search": "Bedrock Knowledge Bases",
            "guard": "Bedrock Guardrails", "logs": "CloudWatch"},
    "gcp": {"label": "Google Vertex AI", "model": "Vertex AI model endpoint", "search": "Vertex AI Search",
            "guard": "Model Armor", "logs": "Cloud Logging"},
}
