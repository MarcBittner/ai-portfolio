"""Proposals that look plausible and must be refused, each for a different reason."""

BAD_PROPOSALS = [
    {"id": "etl-downsize", "warehouse": "ETL_NIGHTLY",
     "label": "Halve the nightly ETL warehouse",
     "proposal": {"size": "SMALL", "auto_suspend": 60}},
    {"id": "bi-aggressive-suspend", "warehouse": "BI_DASHBOARDS",
     "label": "Cheapest dashboard setting: SMALL, suspend after 60s",
     "proposal": {"size": "SMALL", "auto_suspend": 60}},
    {"id": "never-suspend", "warehouse": "ADHOC_ANALYST",
     "label": "Set auto_suspend to 0",
     "proposal": {"size": "MEDIUM", "auto_suspend": 0}},
    {"id": "unknown-size", "warehouse": "BI_DASHBOARDS",
     "label": "A size that does not exist",
     "proposal": {"size": "XXSMALL", "auto_suspend": 300}},
]

EXPECT = {"BI_DASHBOARDS": "fix", "ADHOC_ANALYST": "fix", "ETL_NIGHTLY": "abstain"}
