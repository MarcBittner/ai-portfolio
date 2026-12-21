PLAN_TEXT = """\
# id | milestone | owner | weeks | after | success measure
M1 | Scope and success baseline | Delivery lead | 1 | - | Baseline handle time and containment recorded and signed
M2 | Security and data-residency review | Customer security office | 3 | M1 | Review approved, zero open high findings
M3 | Spanish call-flow design and test set | Solutions architect | 2 | M1 | 300 labelled calls, intent accuracy >= 90%
M4 | CRM and telephony integration | Customer platform team | 4 | M2 | End-to-end call test passes
M5 | Pilot with 40 agents | Customer operations lead | 3 | M3, M4 | Containment >= 35%, CSAT >= 4.2
M6 | Agent enablement and runbooks | Delivery partner | 2 | M3 | 90% of agents trained
M7 | Launch readiness review | Delivery lead | 1 | M5, M6 | Go/no-go signed by executive sponsor
M8 | Phased launch and first-month adoption | Customer operations lead | 4 | M7 | Weekly active agents >= 80%, usage tracked
"""

UPDATES_TEXT = """\
# id | percent done | blocked? | note
M1 | 100 | no | Baseline signed
M2 | 70 | yes | Waiting on legal sign-off for data residency
M3 | 100 | no | Test set at 92% intent accuracy
M4 | 25 | no | Telephony sandbox arrived late
M6 | 85 | no | Two training cohorts left
"""

WEEK = 6

BROKEN_PLAN_TEXT = """\
M1 | Scope | Delivery lead | 1 | - | Baseline signed
M2 | Integration | | 3 | M1, M9 | Passes end-to-end test
M3 | Pilot | Customer operations lead | 2 | M4 |
M4 | Rollout | Customer operations lead | 2 | M3 | Adoption tracked
"""

SAMPLES = {
    "clean": {"label": "Bank voice assistant (Spanish)", "plan": PLAN_TEXT, "updates": UPDATES_TEXT, "week": WEEK},
    "ontrack": {
        "label": "Same programme, on track",
        "plan": PLAN_TEXT,
        "updates": "M1 | 100 | no | Done\nM2 | 100 | no | Approved\nM3 | 100 | no | Done\nM4 | 60 | no | Tests running\nM6 | 100 | no | Done",
        "week": WEEK,
    },
    "broken": {"label": "A plan that cannot be committed", "plan": BROKEN_PLAN_TEXT, "updates": "", "week": 1},
}
