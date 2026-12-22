"""One invented programme: an AI claims assistant for an insurer's 240 claim handlers."""

NAME = "Claims assistant rollout: invented insurer, 240 claim handlers"
NOW_WEEK = 7
COMMITTED_LAUNCH = 14
USERS = 240
WEEKLY_SPEND_AT_FULL_USE = 9000
RAMP_WEEKS = 8
YEAR_WEEKS = 52

# id, name, team, owner, weeks, waits on, needs, success measure, done
MILESTONES = [
    ("scope", "Scope, success measures and baseline", "Customer", "Head of claims operations", 2, [],
     "Claims ops lead, 1 analyst", "Baseline handling time signed off: 38 minutes per claim", True),
    ("sso", "Single sign-on and role access", "Customer", "Identity lead", 2, ["scope"],
     "1 identity engineer", "Handlers sign in with work accounts, roles enforced", True),
    ("eval", "Answer quality evaluation set", "Vendor", "Forward deployed engineer", 3, ["scope"],
     "1 engineer, 2 senior handlers", "95% of 300 reviewed answers judged correct", True),
    ("pilot", "Pilot with 30 handlers", "Vendor", "Delivery lead", 4, ["sso", "eval"],
     "30 handlers, 1 engineer", "80% of pilot users active each week", False),
    ("security", "Security and data retention review", "Customer", "Chief information security officer", 8, ["sso"],
     "2 security reviewers", "Written approval to process claim files", False),
    ("claims", "Claims system integration", "Partner", "Integration partner lead", 8, ["sso"],
     "2 partner engineers, API access", "Claim context loads in under 3 seconds", False),
    ("training", "Training and team champions", "Customer", "Learning and development manager", 3, ["pilot"],
     "12 team leads as champions", "Every team has a trained champion", False),
    ("launch", "Launch to all 240 handlers", "Vendor", "Delivery lead", 2, ["security", "claims", "training"],
     "Support desk, go decision", "60% weekly active use 8 weeks after launch", False),
]

# Each blocker delays one milestone until a decision is taken. "cap" is the share of full use the scope can reach.
BLOCKERS = [
    {"id": "retention", "milestone": "security", "delay": 4, "raised": 5,
     "title": "Security will not approve storing claim attachments",
     "decider": "Chief information security officer",
     "options": [
         {"id": "text", "label": "Launch with claim notes only, attachments later", "delay": 0, "cap": 0.85,
          "tradeoff": "Keeps the date. Handlers still open attachments by hand, so use tops out at 85%."},
         {"id": "reviewer", "label": "Add a second reviewer from the partner", "delay": 1, "cap": 1.0,
          "tradeoff": "Full scope, 1 week later, 10 extra reviewer days."},
     ]},
    {"id": "ratelimit", "milestone": "claims", "delay": 3, "raised": 6,
     "title": "Claims system API rate limit is too low for live lookups",
     "decider": "Customer platform director",
     "options": [
         {"id": "batch", "label": "Sync claim data nightly instead of live", "delay": 0, "cap": 0.9,
          "tradeoff": "Keeps the date. Data is up to a day old, so use tops out at 90%."},
         {"id": "cache", "label": "Partner builds a read cache", "delay": 1, "cap": 1.0,
          "tradeoff": "Live data, 1 week later, 6 extra partner engineer weeks."},
     ]},
    {"id": "leads", "milestone": "training", "delay": 2, "raised": 6,
     "title": "Team leads are not released to train as champions",
     "decider": "Head of claims operations",
     "options": [
         {"id": "release", "label": "Sponsor frees 2 hours a week for each lead", "delay": 0, "cap": 1.0,
          "tradeoff": "Keeps the date. 24 lead hours a week come out of claim work."},
         {"id": "inpilot", "label": "Train champions from the pilot group instead", "delay": 1, "cap": 0.95,
          "tradeoff": "1 week later and fewer teams covered, so use tops out at 95%."},
     ]},
]

# Pilot weeks 1 to 3: weekly active users out of 30, minutes per claim for pilot users.
PILOT = [(14, 37.0), (19, 35.2), (22, 33.6)]
PILOT_NEXT = (25, 32.4)
PILOT_USERS = 30
BASELINE_MINUTES = 38.0
TARGET_MINUTES = 30.0

GATES = [
    ("quality", "Technical", "Evaluation: 95% of reviewed answers correct", "Forward deployed engineer",
     "Latest run: 288 of 300 correct (96%)", True),
    ("access", "Technical", "Single sign-on and role access live", "Identity lead", "Tested with all 30 pilot users", True),
    ("security", "Technical", "Security approval in writing", "Chief information security officer", "Not signed", False),
    ("support", "Organisation", "Support desk has a runbook and named on-call", "Support manager",
     "Draft runbook, no on-call named", False),
    ("champions", "Organisation", "Every team has a trained champion", "Learning and development manager",
     "Waiting on team leads", False),
    ("adoption", "Adoption", "Pilot weekly active use at 80% or more", "Delivery lead", "", False),
]
