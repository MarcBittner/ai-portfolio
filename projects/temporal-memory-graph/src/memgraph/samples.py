"""Invented work stream of one user. Order is the order the assistant learned things."""

NOTES = [
    ("2026-08-03", "message", "My sister Anna lives in Boston and wants us to visit in the spring."),
    ("2026-08-05", "profile", "Priya is Product Manager. Priya works at Northwind Labs."),
    ("2026-08-05", "profile", "Marco is Design Lead. Marco works at Northwind Labs."),
    ("2026-08-10", "doc", "Marco owns the Q4 roadmap. The Q4 roadmap is in draft."),
    ("2026-08-11", "doc", "The billing migration is on track. Dana owns the billing migration."),
    ("2026-08-12", "message", "Dana reports to Priya. Dana is Staff Engineer."),
    ("2026-08-14", "doc", "The Q4 roadmap depends on the billing migration."),
    ("2026-08-20", "calendar", "I live in Chicago. Lunch with my friend Lee on Friday."),
    ("2026-09-02", "message", "Lee is working on the Android beta."),
    ("2026-09-09", "doc", "The Android beta is on track. The Android beta is due 2026-11-30."),
    ("2026-09-15", "message", "Lee joined Cobalt Health."),
    ("2026-09-24", "standup", "The billing migration is now blocked, waiting on the payments vendor."),
    ("2026-10-02", "standup", "The Q4 roadmap is blocked until billing lands."),
    ("2026-10-18", "message", "Anna moved to Denver last weekend and loves it."),
    ("2026-10-27", "standup", "The billing migration is now on track again."),
    ("2026-11-02", "doc", "The Q4 roadmap was marked approved."),
    ("2026-11-04", "profile", "Priya was promoted to Head of Product."),
    ("2026-11-12", "message", "The Android beta is at risk, the sign-in screen keeps crashing."),
    ("2026-11-20", "doc", "Correction for the minutes: Priya took over the Q4 roadmap on October 1."),
    ("2026-12-01", "standup", "Dana is now working on the Android beta."),
]

QUESTIONS = [
    "Where does my sister live?",
    "What is the job title of the person who owns the Q4 roadmap?",
    "What is the status of the Q4 roadmap?",
    "What is the status of what the Q4 roadmap depends on?",
    "Where does Marco live?",
]
