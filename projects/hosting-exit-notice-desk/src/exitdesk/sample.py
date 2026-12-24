"""An invented platform team, halfway through moving its clients from a hosted data centre to AWS."""
from .model import Plan

SAMPLE = Plan.model_validate({
    "as_of": "2027-01-04",
    "hosting": {
        "notice_due": "2027-01-29", "term_end": "2027-07-31", "monthly_fee": 385_000,
        "renewal_months": 12, "renewal_uplift_pct": 4, "extension_months": 3, "extension_premium_pct": 15,
        "holdover_pct": 150, "holdover_max_months": 1,
    },
    "aws": {
        "baseline_monthly": 410_000, "spent_to_date": 1_190_000, "build_share_pct": 40,
        "years": [{"end": "2027-09-30", "commitment": 6_400_000}, {"end": "2028-09-30", "commitment": 8_600_000}],
    },
    "team": {
        "devops": {"us": 3, "india": 4, "run_us": 1, "run_india": 1},
        "cloud": {"us": 3, "india": 3, "run_us": 1, "run_india": 1},
        "systems": {"us": 3, "india": 3, "run_us": 1, "run_india": 1},
    },
    "contractors": {"lead_weeks": 5, "us_weekly": 8_400, "india_weekly": 3_100},
    "work": [
        {"name": "Document intake for the AI team", "end": "2027-06-27", "us": {"devops": 1},
         "cost_per_week": 21_000, "why": "Two client launches wait for it"},
        {"name": "Developer portal", "end": "2027-08-29", "us": {"cloud": 1}, "india": {"devops": 1},
         "cost_per_week": 4_500, "why": "Saves engineers time, no client date"},
        {"name": "Snowflake account split", "end": "2027-04-25", "india": {"systems": 1, "cloud": 1},
         "cost_per_week": 9_000, "why": "Finance wants cost per client"},
        {"name": "Kubernetes version upgrade", "end": "2027-03-28", "india": {"devops": 1}, "can_pause": False,
         "why": "Support for the old version ends"},
    ],
    "environments": [
        {"name": "Shared partner feeds", "weeks": 4, "started": True, "devops": 1, "cloud": 1, "systems": 1,
         "bake_weeks": 2, "aws_monthly": 24_000},
        {"name": "Copperleaf Bank", "weeks": 8, "devops": 1, "cloud": 1, "systems": 1, "us_only": True,
         "after": "Shared partner feeds", "bake_weeks": 4, "aws_monthly": 88_000,
         "freezes": [{"start": "2027-03-25", "end": "2027-04-04"}, {"start": "2027-06-24", "end": "2027-07-05"}],
         "freeze_credit": 40_000},
        {"name": "Fernhill Grocers", "weeks": 7, "devops": 1, "cloud": 1, "systems": 1, "bake_weeks": 2,
         "aws_monthly": 71_000, "freezes": [{"start": "2027-11-01", "end": "2028-01-09"}], "freeze_credit": 90_000},
        {"name": "Skylark Air", "weeks": 8, "devops": 1, "cloud": 1, "systems": 1, "bake_weeks": 3,
         "aws_monthly": 96_000, "freezes": [{"start": "2027-06-12", "end": "2027-09-06"}], "freeze_credit": 120_000},
        {"name": "Tidewater Cards", "weeks": 7, "cloud": 1, "systems": 1, "us_only": True,
         "bake_weeks": 4, "aws_monthly": 64_000, "freezes": [{"start": "2027-06-24", "end": "2027-07-05"}],
         "freeze_credit": 35_000},
        {"name": "Juniper Shoes", "weeks": 5, "devops": 1, "systems": 1, "bake_weeks": 2, "aws_monthly": 38_000,
         "freezes": [{"start": "2027-11-01", "end": "2028-01-09"}], "freeze_credit": 50_000},
    ],
    "finished": [
        {"name": "Reporting service", "planned": 5, "actual": 5},
        {"name": "Email sender", "planned": 4, "actual": 5},
        {"name": "Bramble Coffee", "planned": 6, "actual": 7},
        {"name": "Oakline Hotels", "planned": 7, "actual": 9},
        {"name": "Pinecrest Fuel", "planned": 6, "actual": 6},
        {"name": "Marigold Beauty", "planned": 5, "actual": 7},
        {"name": "Slate Outdoor", "planned": 6, "actual": 8},
        {"name": "Heron Credit Union", "planned": 8, "actual": 13},
        {"name": "Willow Books", "planned": 4, "actual": 4},
    ],
}).model_dump(mode="json")
