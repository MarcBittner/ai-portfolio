def facts(**over) -> dict:
    base = {
        "claimed": 385, "holds": 38, "low": 20, "high": 56,
        "tasks": [
            {"task": "Claim file summaries", "team": "Claims", "verdict": "proven", "reason": "8.4 minutes an item.",
             "claimed": 210, "holds": 63, "low": 47, "high": 80},
            {"task": "Policy change letters", "team": "Policy service", "verdict": "costs", "reason": "Many come back.",
             "claimed": 90, "holds": -25, "low": -39, "high": -11},
            {"task": "Contract clause search", "team": "Legal", "verdict": "unjudged",
             "reason": "Only 4 regular users can be measured.", "claimed": 85, "holds": 0, "low": 0, "high": 0},
        ],
        "plan": [{"task": "Claim file summaries", "action": "spread", "people": 14, "cost": 8, "gain": 38},
                 {"task": "Policy change letters", "action": "stop", "people": 13, "cost": 2, "gain": 11}],
        "plan_hours": 10, "plan_gain": 49, "waiting": [],
        "rate": 58, "seats": 40, "seat_price": 30,
    }
    return base | over


GOOD = {
    "opening": "Teams claim {claimed} every four weeks. We can stand behind {holds}.",
    "works": [{"task": "Claim file summaries", "text": "Summaries free {holds}, against {claimed} claimed."}],
    "not_yet": [{"task": "Policy change letters", "text": "Letters cost the team {lost} because many come back."},
                {"task": "Contract clause search", "text": "There are too few users to judge the {claimed} claimed."}],
    "next": "I will put {plan_hours} into this plan and expect {plan_gain} from it.",
}
