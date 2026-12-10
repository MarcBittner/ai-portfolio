"""Synthetic pull requests."""

SAMPLES = {
    "clean": {"title": "New client environment", "pr": "Add environment for engagement aster (EU data)",
              "spec": {"engagement": "aster"}},
    "agent": {"title": "Pull request from a coding agent", "pr": "agent: set up an environment to test the report generator",
              "spec": {"engagement": "birch", "author": "coding-agent", "identity": "static-key", "credential_hours": 72,
                       "egress": ["packages.internal", "*"], "image_signed": False, "sbom": "code-only"}},
    "rushed": {"title": "Rushed Friday request", "pr": "Client demo Monday: public environment for cedar, give me admin",
               "spec": {"engagement": "cedar", "region": "us-east-1", "admin_access": "standing", "edge": "external-open",
                        "ai_budget": 0, "monthly_budget": 400}},
}
