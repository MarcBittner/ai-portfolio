def facts(**change) -> dict:
    base = {
        "period": "2 to 29 Nov 2026 against 5 Oct to 1 Nov 2026",
        "totals": {
            "all_before": 1000, "all_now": 1050, "nonbranded_before": 800, "nonbranded_now": 600,
            "branded_before": 200, "branded_now": 450,
        },
        "causes": {"demand": -20, "ranking": -100, "ai_answers": -90, "click_rate": 10},
        "push": {"channel": "YouTube", "topic": "electrolyte", "clicks": 230},
        "answers": {"cited": 4, "tracked": 20},
        "going": [
            {"rank": 1, "title": "Bring back electrolytes", "forecast": "30 to 90 more clicks in 28 days"},
            {"rank": 3, "title": "Refresh keto food list", "forecast": "20 to 60 more clicks in 28 days"},
        ],
        "held": [{"title": "New title: magnesium", "reason": "Names a disease (insomnia)."}],
        "results": [],
        "measure_from": "14 Dec",
        "measure_to": "10 Jan 2027",
    }
    return base | change


GOOD = (
    "Clicks from Google rose 5% to 1,050. That hides the real story, because non-branded clicks fell 25%, "
    "from 800 to 600.\n\nBranded searches grew after the YouTube video on electrolyte, which brought 230 clicks. "
    "Lower positions cost 100 clicks and AI answers cost 90. AI answers cite the site 4 times out of 20.\n\n"
    "This month the teams start with #1, bringing back electrolytes, for 30 to 90 more clicks. "
    "Then #3, the keto food list refresh, for 20 to 60. One title for magnesium is held by the claims check. "
    "Results are read from 14 Dec to 10 Jan 2027."
)
