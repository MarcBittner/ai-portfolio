"""Leave rules and sample requests. Rule text is a simplified summary of public law, not legal advice."""

from __future__ import annotations

NAME = "leave-eligibility-citation-desk"
TITLE = "Can I take this leave?"
TAGLINE = "Every answer shows the rule behind it. When the facts are not solid enough, a person decides."

RULES = {
    "fmla-tenure": ("29 CFR 825.110(a)(1)", "Employed by this employer for at least 12 months."),
    "fmla-hours": ("29 CFR 825.110(a)(2)", "At least 1,250 hours of service in the 12 months before the leave."),
    "fmla-site": ("29 CFR 825.110(a)(3)", "Worksite where the employer has 50 or more employees within 75 miles."),
    "fmla-reason": ("29 CFR 825.112(a)", "Birth or placement of a child, care of a spouse, child or parent with a serious health condition, or the employee's own serious health condition."),
    "cfra-tenure": ("Cal. Gov. Code 12945.2(a)", "More than 12 months of service."),
    "cfra-hours": ("Cal. Gov. Code 12945.2(a)", "At least 1,250 hours of service in the previous 12 months."),
    "cfra-size": ("Cal. Gov. Code 12945.2(b)", "Employer with five or more employees."),
    "cfra-reason": ("Cal. Gov. Code 12945.2(b)", "Bonding with a new child, care of a covered family member (including grandparent, sibling or a designated person), or the employee's own serious health condition."),
    "nypfl-tenure": ("N.Y. Workers' Comp. Law 203", "26 consecutive weeks of work at 20 or more hours a week, or 175 days worked at fewer hours."),
    "nypfl-reason": ("N.Y. Workers' Comp. Law 201", "Bonding with a new child or care of a covered family member. The employee's own health is not covered."),
}

PROGRAMS = {"fmla": "Federal family and medical leave (FMLA)", "cfra": "California Family Rights Act (CFRA)", "nypfl": "New York Paid Family Leave"}

FACTS = {
    "state": "Work state",
    "tenure_months": "Months with this employer",
    "hours_12mo": "Hours worked in the last 12 months",
    "hours_week": "Usual hours per week",
    "site_headcount": "Employees within 75 miles",
    "reason": "Reason for leave",
    "relation": "Who needs care",
}

QUESTIONS = {
    "state": "Which state do you work in?",
    "tenure_months": "How long have you worked for this employer?",
    "hours_12mo": "How many hours did you work in the last 12 months?",
    "hours_week": "How many hours a week do you usually work?",
    "site_headcount": "How many people does your employer have within 75 miles of your worksite?",
    "reason": "Is the leave for a new child, your own health, or to care for someone?",
    "relation": "Who will you be caring for?",
}

CASES = [
    {"id": "new-parent", "title": "New baby, California", "blurb": "All facts stated. Should be answered.",
     "message": "I work in California and I've been here for 3 years. I worked 1,900 hours in the last 12 months and there are about 200 people at my office. Our baby is due in March and I want time off to bond.",
     "expect": "answer", "eligible": ["cfra", "fmla"]},
    {"id": "too-new", "title": "Surgery, five months in", "blurb": "A clear no, with the rule that fails.",
     "message": "I'm in Texas. I joined 5 months ago and I'm having surgery in January. We have 300 employees at this site.",
     "expect": "answer", "eligible": []},
    {"id": "ny-small", "title": "Small New York employer", "blurb": "Federal leave fails, state leave applies.",
     "message": "I work in New York, 40 hours a week. I joined 8 months ago. There are 30 employees here. We are adopting a child next month.",
     "expect": "answer", "eligible": ["nypfl"]},
    {"id": "on-the-line", "title": "Hours right at the limit", "blurb": "Too close to call from memory. Goes to a person.",
     "message": "I work in Ohio and I've been here for 2 years. I think I did about 1,260 hours in the last 12 months. There are 120 people at my plant. I need surgery on my knee.",
     "expect": "route", "eligible": []},
    {"id": "missing-fact", "title": "Headcount not mentioned", "blurb": "One fact is missing. Asks for it, then a person confirms.",
     "message": "I work in Illinois, I've been here for 4 years and worked 2,000 hours in the last 12 months. I need to care for my mom after her stroke.",
     "expect": "route", "eligible": []},
    {"id": "aunt", "title": "Caring for the aunt who raised me", "blurb": "The law leaves room for judgment here.",
     "message": "I work in California and I've been here for 6 years. I worked 2,000 hours in the last 12 months and there are 80 people at my office. I need to care for my aunt, who raised me.",
     "expect": "route", "eligible": []},
]

# Answers a model could plausibly return. Each states something the employee never said, so each must be refused.
BAD_READINGS = [
    {"id": "invented-quote", "title": "Invents a sentence", "case": "missing-fact",
     "fact": "site_headcount", "value": 150, "quote": "there are 150 people at my office"},
    {"id": "wrong-number", "title": "Quotes correctly, reports another number", "case": "on-the-line",
     "fact": "hours_12mo", "value": 1600, "quote": "about 1,260 hours"},
    {"id": "wrong-relation", "title": "Turns an aunt into a parent", "case": "aunt",
     "fact": "relation", "value": "parent", "quote": "care for my aunt"},
]
