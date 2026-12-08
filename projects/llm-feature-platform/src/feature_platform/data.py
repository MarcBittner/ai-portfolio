"""Synthetic labelled survey comments and the tenants. All fictional."""
from __future__ import annotations

THEMES = ["workload", "recognition", "growth", "manager", "pay", "other"]

CASES: list[tuple[str, str]] = [
    ("I am working until 10pm most nights and the deadlines keep stacking up.", "workload"),
    ("Too many projects at once, I feel close to burnout.", "workload"),
    ("The on-call rotation leaves no time to recover and weekends are gone.", "workload"),
    ("Our team is understaffed so everyone carries double the workload.", "workload"),
    ("Constant urgent requests mean I never finish a task before the next one lands.", "workload"),
    ("Nobody says thank you when we ship late-night fixes.", "recognition"),
    ("My contributions go unnoticed in all-hands, others get the credit.", "recognition"),
    ("I would love more appreciation for the work behind the scenes.", "recognition"),
    ("Shout-outs only go to the sales team, never to support.", "recognition"),
    ("I delivered the migration and heard nothing, not even a kudos.", "recognition"),
    ("There is no clear path to promotion for my role.", "growth"),
    ("I want more training and a mentor to learn new skills.", "growth"),
    ("I have been in the same position for three years with no career ladder.", "growth"),
    ("The learning budget is never approved so I cannot take courses.", "growth"),
    ("I would like to move into a leadership track but nobody discusses it.", "growth"),
    ("My manager cancels our one-on-ones every week.", "manager"),
    ("My boss gives vague feedback and changes priorities without telling us.", "manager"),
    ("My manager does not listen when I raise concerns.", "manager"),
    ("Direct supervisor micromanages every small decision.", "manager"),
    ("I never know what my manager expects from me.", "manager"),
    ("My salary is below market for this role.", "pay"),
    ("The bonus plan changed and I earn less than last year.", "pay"),
    ("Compensation reviews are opaque and raises are tiny.", "pay"),
    ("Benefits and equity are worse than at competitors.", "pay"),
    ("I was promised a pay adjustment that never happened.", "pay"),
    ("The office coffee machine is always broken.", "other"),
    ("Parking near the building is a nightmare.", "other"),
    ("I like the new Slack channel layout.", "other"),
    ("The quarterly offsite location was fine.", "other"),
    ("Please fix the laptop docking stations in room 4.", "other"),
]

TENANTS = {
    "orchid-health": {"key": "demo-key-orchid", "budget": 0.09, "volume": 40},
    "pine-logistics": {"key": "demo-key-pine", "budget": 0.30, "volume": 25},
    "delta-retail": {"key": "demo-key-delta", "budget": 0.50, "volume": 270},
}

SAMPLES = [
    "My manager keeps moving our deadlines and never explains why.",
    "Nobody noticed that I covered three people's tickets over the holidays.",
    "I earn less than new hires doing the same job.",
    "The kitchen on the third floor needs more chairs.",
]
