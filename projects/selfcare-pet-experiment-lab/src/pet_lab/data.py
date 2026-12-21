EXPERIMENTS = {
    "reminder-tone": {
        "name": "Reminder tone: pet voice vs plain text",
        "metric": "Daily check-in rate",
        "guardrail": "Notification opt-out rate",
        "control": {"label": "Plain reminder", "rate": 0.31, "optout": 0.040},
        "treatment": {"label": "Pet asks for help", "rate": 0.345, "optout": 0.041},
        "min_lift": 0.02,
        "checklist": {"hypothesis": True, "guardrail_metric": True, "sample_size_set": True, "rollback_flag": True, "owner": True, "analytics_event_reviewed": True},
    },
    "quest-count": {
        "name": "Daily quests: 3 vs 5",
        "metric": "Quests completed per active day (share finishing 1+)",
        "guardrail": "Day-7 return rate drop",
        "control": {"label": "3 quests", "rate": 0.52, "optout": 0.060},
        "treatment": {"label": "5 quests", "rate": 0.54, "optout": 0.085},
        "min_lift": 0.02,
        "checklist": {"hypothesis": True, "guardrail_metric": True, "sample_size_set": True, "rollback_flag": True, "owner": True, "analytics_event_reviewed": True},
    },
    "breathing-first": {
        "name": "Open on the breathing exercise",
        "metric": "Day-1 exercise completion",
        "guardrail": "Session length drop",
        "control": {"label": "Open on pet home", "rate": 0.27, "optout": 0.030},
        "treatment": {"label": "Open on breathing", "rate": 0.272, "optout": 0.030},
        "min_lift": 0.02,
        "checklist": {"hypothesis": True, "guardrail_metric": True, "sample_size_set": True, "rollback_flag": True, "owner": True, "analytics_event_reviewed": True},
    },
    "mood-card": {
        "name": "Mood insight card after 7 check-ins",
        "metric": "Day-14 retention",
        "guardrail": "Check-in skip rate",
        "control": {"label": "No card", "rate": 0.22, "optout": 0.050},
        "treatment": {"label": "Mood card", "rate": 0.265, "optout": 0.050},
        "min_lift": 0.02,
        "checklist": {"hypothesis": True, "guardrail_metric": True, "sample_size_set": False, "rollback_flag": True, "owner": True, "analytics_event_reviewed": False},
    },
}

CHECKLIST_LABELS = {
    "hypothesis": "Written hypothesis with the expected direction",
    "guardrail_metric": "Guardrail metric named",
    "sample_size_set": "Sample size set before the test starts",
    "rollback_flag": "Feature flag can switch it off without a release",
    "owner": "One named owner",
    "analytics_event_reviewed": "Analytics events reviewed by a second engineer",
}

IDEAS = [
    {"id": "I1", "title": "Pet asks a friend for help (social support nudge)", "impact": 8, "confidence": 4, "effort": 5, "derisk": "Fake-door button, count taps for 3 days"},
    {"id": "I2", "title": "Guided CBT thought-record exercise", "impact": 7, "confidence": 6, "effort": 6, "derisk": "Paper prototype with 8 users, then a single hard-coded flow"},
    {"id": "I3", "title": "Phone-free evening mode with pet sleep", "impact": 9, "confidence": 3, "effort": 8, "derisk": "Remote flag on 2% of users, one OS-level reminder only"},
    {"id": "I4", "title": "Mood insight card after 7 check-ins", "impact": 6, "confidence": 7, "effort": 3, "derisk": "Compute from existing events, ship behind a flag"},
    {"id": "I5", "title": "Pet outfit shop paid with self-care points", "impact": 5, "confidence": 6, "effort": 4, "derisk": "Static catalogue of 6 items, no payments"},
    {"id": "I6", "title": "Self-care routine template library", "impact": 8, "confidence": 5, "effort": 4, "derisk": "Three hand-written templates in onboarding"},
]

QUESTS = {"checkin": 10, "breathing": 15, "gratitude": 12}
