"""Invented review log and work products, dated back from the Monday of the current week."""
from datetime import date, timedelta

from .models import Row

DAYS_BEFORE = {"analysis": 10, "design": 15, "development": 20, "evaluation": 6}

# Per group: share of the old time to sign-off, share that comes back as rework, and the double reads per stage as
# "lead flags / second reader's flags", oldest first.
HISTORY = {
    "Sales academy": (0.48, 0.41, {
        "analysis": "gap/gap -/cause -/- -/cause",
        "design": "verb/verb -/- tested/tested -/level -/- -/tested,verb",
        "development": "check/check -/practice source/source check/check -/-",
        "evaluation": "-/- -/- -/- -/-"}),
    "Frontline safety": (0.72, 0.05, {
        "analysis": "cause/cause -/- gap/gap -/-",
        "design": "tested/tested -/- verb/verb level/level -/- practice/practice",
        "development": "practice/practice -/- check/check -/- source/source",
        "evaluation": "transfer/transfer level/level -/transfer check/check -/-"}),
    "Systems training": (0.66, 0.11, {
        "analysis": "gap/gap -/- cause/cause -/- check/check",
        "design": "tested/tested verb/verb level/level tested/tested -/source practice/practice -/- check/check",
        "development": "practice,check/- source/source check,practice/practice level/- -/-",
        "evaluation": "transfer/transfer -/- tested/tested -/-"}),
    "New-hire onboarding": (0.63, 0.16, {
        "analysis": "gap/gap -/-",
        "design": "tested/tested verb/verb -/practice practice/practice -/verb -/-",
        "development": "check/check -/- practice/practice -/-",
        "evaluation": "transfer/transfer -/confidential -/- tested/tested"}),
    "Leadership programs": (0.78, 0.04, {
        "analysis": "gap/gap cause/cause -/- -/check check/check",
        "design": "verb/verb -/- tested/tested",
        "development": "-/-",
        "evaluation": "transfer/transfer level/level -/- -/-"}),
}

TOPICS = {
    "Sales academy": ["Renewal calls", "Quoting a bundle", "First discovery call", "Handover to service",
                      "Pipeline hygiene", "Competitor questions"],
    "Frontline safety": ["Lifting in pairs", "Spill response", "Working at height", "Forklift crossings",
                         "Hot surfaces", "Shift handover"],
    "Systems training": ["Purchase requests", "Closing a ticket", "Expense coding", "Stock transfer",
                         "Contract upload", "Month-end checks"],
    "New-hire onboarding": ["First week plan", "Meet your team", "Timekeeping", "Security basics",
                            "Benefits choices", "Buddy guide"],
    "Leadership programs": ["Weekly one-to-ones", "Giving feedback", "Setting goals", "Delegating",
                            "Hiring interviews", "Running a review"],
}

# (number, group, stage, title, lead's flags; None means the lead has not read it yet)
DUE = [
    (401, "Sales academy", "analysis", "Discounts in renewal calls", "-"),
    (402, "Sales academy", "analysis", "Slow follow-up on web leads", "-"),
    (403, "Sales academy", "design", "Price objections, second call", "-"),
    (404, "Sales academy", "design", "Quoting a three-part bundle", "-"),
    (406, "Sales academy", "design", "Opening a discovery call", "verb"),
    (407, "Sales academy", "development", "Competitor questions, branching module", "-"),
    (409, "Sales academy", "development", "Handover to service, job aid", "check"),
    (410, "Sales academy", "development", "Pipeline hygiene, short video", None),
    (411, "Sales academy", "evaluation", "Renewal calls, six-week check", "-"),
    (412, "Frontline safety", "analysis", "Near misses at the loading dock", "gap"),
    (405, "Frontline safety", "design", "Clearing a jam on the packing line", "verb"),
    (413, "Frontline safety", "design", "Forklift crossings, new layout", "-"),
    (414, "Frontline safety", "design", "Spill response, night shift", "practice"),
    (416, "Frontline safety", "design", "Working at height, refresher", "-"),
    (418, "Frontline safety", "development", "Lifting in pairs, floor cards", "-"),
    (419, "Frontline safety", "development", "Hot surfaces, simulation", "-"),
    (420, "Frontline safety", "evaluation", "Shift handover, audit form", "transfer"),
    (421, "Frontline safety", "evaluation", "Spill response, drill scoring", "-"),
    (422, "Systems training", "analysis", "Wrong cost codes on expenses", "-"),
    (424, "Systems training", "design", "Purchase requests over the limit", "source"),
    (425, "Systems training", "design", "Stock transfer between sites", "-"),
    (426, "Systems training", "development", "Closing a ticket, click-through", "practice"),
    (427, "Systems training", "development", "Contract upload, job aid", "check"),
    (429, "Systems training", "development", "Month-end checks, simulation", None),
    (430, "Systems training", "evaluation", "Expense coding, error count", "-"),
    (431, "New-hire onboarding", "analysis", "Early leavers in the first 90 days", "-"),
    (432, "New-hire onboarding", "design", "First week plan for remote staff", "verb"),
    (433, "New-hire onboarding", "design", "Security basics, day one", "-"),
    (434, "New-hire onboarding", "design", "Buddy guide", "-"),
    (435, "New-hire onboarding", "development", "Timekeeping, walk-through", "-"),
    (436, "New-hire onboarding", "development", "Benefits choices, explainer", "-"),
    (437, "New-hire onboarding", "evaluation", "Timekeeping, week-four check", "-"),
    (438, "Leadership programs", "analysis", "Late performance reviews", "-"),
    (440, "Leadership programs", "design", "Weekly one-to-ones that solve problems", "-"),
    (441, "Leadership programs", "development", "Giving feedback, practice cards", "check"),
    (443, "Leadership programs", "evaluation", "Hiring interviews, panel notes", "-"),
]

DOCUMENTS = {
    "LX-401": """Title: Discounts in renewal calls
Audience: 64 renewal reps
Performance gap: 58% of renewals close with a discount above 10%. The target is 25% [S1]
Root cause: Reps are paid on the number of renewals closed, so a discount is the quickest way to the monthly bonus [S2]
Sources:
S1. Renewal report, 1,120 contracts, last two quarters
S2. Interviews with nine reps and three managers
Recommended solution: A 40-minute module on holding the price, with two role plays
AI use: Interview notes grouped into themes, first draft of this page
Checked by: Performance consultant, sales
""",
    "LX-403": """Title: Price objections, second call
Audience: 64 renewal reps
Performance gap: Reps often give in too early when a client says the price is too high.
Sources:
S1. Call recordings, 35 second calls, last month
Objectives:
O1. Name the four kinds of price objection
O2. Answer a price objection without lowering the price in the first reply
O3. Agree the next step before the call ends
Practice:
P1 (O1). Sort ten recorded objections into the four kinds, with feedback [S1]
P2 (O2). Reply to six objections by voice and compare with a strong example
P3 (O3). Role play the last two minutes of a call, once now and once a week later
Assessment:
A1 (O1). Matching quiz, four kinds
A2 (O2). Role play with a manager, scored with a checklist
On-the-job measure: Review of ten calls per rep after six weeks, share of first replies that hold the price
AI use: Objection examples and first draft of the role play script
Checked by: Lead designer, sales
""",
    "LX-405": """Title: Clearing a jam on the packing line
Audience: 210 line operators on three shifts
Performance gap: 17 of 40 observed jams were cleared with the power still on. The target is none [S1]
Sources:
S1. Floor observations, 40 jams, four weeks
S2. Incident log, last twelve months
Objectives:
O1. Understand why stored energy is dangerous
O2. Isolate and lock the line before reaching into the machine
O3. Hand the line back to the next operator after a jam
Practice:
P1 (O1). Watch two short clips and predict what moves, with feedback
P2 (O2). Lock out a training panel in pairs, one doing and one checking
P3 (O3). Talk through a handback with the shift lead, using the card
Assessment:
A1 (O1). Scenario with three choices, taken from the incident log [S2]
A2 (O2). Multiple-choice question on the order of the lockout steps
On-the-job measure: 40 jams observed again after eight weeks, share cleared with the power off
AI use: First draft of the clips script and the assessment items
Checked by: Lead designer, safety
""",
    "LX-424": """Title: Purchase requests over the limit
Audience: 90 buyers and team assistants
Performance gap: 44% of requests over the limit come back for a missing quote. The target is 10% [S1]
Sources:
S1. Request log, 600 requests, last quarter
S2. Eight screen-share sessions with buyers
Objectives:
O1. List the three papers a request over the limit needs
O2. Submit a complete request over the limit in the live system
Practice:
P1 (O1). Match papers to six sample requests, with feedback
P2 (O2). Submit two requests in the training system, the second without hints [S2]
Assessment:
A1 (O1). Short quiz on the three papers
A2 (O2). Submit a request in the training system, checked against the log rules
On-the-job measure: Error rate per month in the request log, three months after launch
Design note: Learners forget 70% of new steps within a day, so the job aid comes first [S3]
AI use: First draft of the sample requests and this design note
Checked by: Lead designer, systems
""",
    "LX-437": """Title: Timekeeping, week-four check
Audience: New hires in week four
Sources:
S1. Payroll corrections, 85 new hires, last quarter
Objectives:
O1. Enter a full week of hours without a correction
O2. Correct a missed entry before the payroll cut-off
Assessment:
A1 (O1). Observed entry of a sample week in the live tool
A2 (O2). Correct two planted errors in the training tool
On-the-job measure: Payroll corrections per month for the group, compared with last quarter [S1]
Example used in item A2: Employee ID 448210, missed entry on Tuesday, reply to new.starter@example.com
AI use: Sample week and planted errors drafted from payroll exports
Checked by: Lead designer, onboarding
""",
    "LX-440": """Title: Weekly one-to-ones that solve problems
Audience: 48 first-time managers
Performance gap: 6 in 10 team members say their one-to-one is a status update. The target is 2 in 10 [S1]
Sources:
S1. Pulse questions, 310 answers, spring
S2. Twelve recorded one-to-ones, shared with consent
Objectives:
O1. Open a one-to-one with the other person's topic
O2. Agree one action and its owner before the meeting ends
Practice:
P1 (O1). Rewrite five openings from real recordings, with feedback [S2]
P2 (O2). Role play the last five minutes in threes, repeated two weeks later
Assessment:
A1 (O1). Role play of an opening, scored by a peer with a checklist
A2 (O2). Observed one-to-one in week three
On-the-job measure: Observation of one meeting per manager after eight weeks, plus the same pulse questions
AI use: Themes from the recordings and first draft of the checklist
Checked by: Lead designer, leadership
""",
}

GUIDE = {"trap_group": "Sales academy", "trap_stage": "design", "sample_piece": "LX-405", "recovery_piece": "LX-424"}


def flags(text: str) -> list[str]:
    return [] if text == "-" else text.split(",")


def rows(today: date) -> list[Row]:
    monday = today - timedelta(days=today.weekday())
    out, number = [], 200
    for group, (signoff, rework, stages) in HISTORY.items():
        for stage, spec in stages.items():
            pairs = spec.split()
            base = DAYS_BEFORE[stage]
            for i, pair in enumerate(pairs):
                lead, second = pair.split("/")
                number += 1
                out.append(Row(
                    work_id=f"LX-{number}", date=monday - timedelta(days=50 - i * 44 // len(pairs)), group=group,
                    stage=stage, title=f"{TOPICS[group][i % 6]}, {'part two' if i > 5 else 'draft'}",
                    lead_flags=flags(lead), second_flags=flags(second), baseline_days=base,
                    signoff_days=round(base * signoff, 1), rework_days=round(base * rework, 1)))
    out += [Row(work_id=f"LX-{n}", date=monday, group=g, stage=s, title=t, status="due",
                lead_flags=None if f is None else flags(f)) for n, g, s, t, f in DUE]
    return out
