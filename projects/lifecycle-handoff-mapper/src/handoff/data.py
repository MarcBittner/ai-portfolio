"""Invented People workflows: who does each step today, in which system, with which fields."""

SENSITIVE = {"salary", "national_id", "date_of_birth", "medical_note", "check_report", "performance_rating"}


def _s(sid, name, system, owner, reads, writes, minutes, *, decision="", judgment="", reversible=True, source="api", handoff="ticket", external=False):
    return {"id": sid, "name": name, "system": system, "owner": owner, "reads": reads, "writes": writes, "minutes": minutes,
            "decision": decision, "judgment": judgment, "reversible": reversible, "source": source, "handoff": handoff, "external": external}


WORKFLOWS = {
    "onboarding": {
        "title": "Onboarding", "runs_per_month": 40,
        "steps": [
            _s("record", "Create the employee record from the signed offer", "HRIS", "People Ops", ["name", "start_date", "team"], ["employee_id"], 15, handoff="email"),
            _s("salary", "Set salary and pay band", "Payroll", "Total Rewards", ["salary", "level"], ["salary"], 20, decision="pay", handoff="email"),
            _s("check", "Order the background check", "Screening vendor", "People Ops", ["name", "date_of_birth", "national_id"], ["check_id"], 10, external=True, reversible=False),
            _s("accounts", "Open accounts for the role", "Identity provider", "IT", ["employee_id", "team", "level"], ["account_id"], 25, handoff="chat"),
            _s("laptop", "Order a laptop", "Ticketing", "Workplace", ["employee_id", "start_date", "location"], ["ticket_id"], 10, handoff="spreadsheet", source="spreadsheet"),
            _s("plan", "Draft the first-week plan", "Docs", "Manager", ["name", "team", "start_date"], ["plan_doc"], 30, source="api"),
            _s("welcome", "Send the welcome message", "Email", "People Ops", ["name", "start_date"], [], 10, reversible=False),
        ],
    },
    "background-check": {
        "title": "Background check", "runs_per_month": 40,
        "steps": [
            _s("consent", "Confirm the candidate signed consent", "ATS", "People Ops", ["name", "consent_signed"], [], 5),
            _s("order", "Send the order to the screening vendor", "Screening vendor", "People Ops", ["name", "date_of_birth", "national_id"], ["check_id"], 10, external=True, reversible=False),
            _s("chase", "Chase a check that is still open", "Screening vendor", "People Ops", ["check_id", "check_status"], [], 15, handoff="email"),
            _s("clear", "Mark a clear result in the hiring record", "ATS", "People Ops", ["check_status"], ["check_flag"], 5),
            _s("review", "Read a result that is not clear", "Screening vendor", "People Ops and Legal", ["check_report"], ["review_note"], 45,
               judgment="A finding has to be weighed against the role and local law.", handoff="email"),
            _s("outcome", "Decide whether the offer stands", "ATS", "Hiring lead", ["review_note"], ["offer_status"], 30, decision="hiring", reversible=False),
        ],
    },
    "leave": {
        "title": "Leave", "runs_per_month": 120,
        "steps": [
            _s("intake", "Read the leave request", "Chat", "People Ops", ["employee_id", "dates", "leave_type"], ["case_id"], 8, handoff="chat", source="free text"),
            _s("balance", "Check the balance and the policy", "HRIS", "People Ops", ["employee_id", "leave_balance", "leave_type"], [], 10),
            _s("medical", "Assess a medical or family leave", "Case file", "People Partner", ["medical_note"], ["leave_decision"], 40,
               judgment="Protected leave depends on the person's situation and local law.", handoff="email"),
            _s("record", "Record approved leave", "HRIS", "People Ops", ["employee_id", "dates"], ["leave_record"], 10, handoff="email"),
            _s("payroll", "Adjust pay for unpaid days", "Payroll", "Payroll team", ["employee_id", "salary", "dates"], ["pay_adjustment"], 20,
               decision="pay", handoff="spreadsheet", source="spreadsheet"),
            _s("cover", "Tell the manager who is away", "Chat", "People Ops", ["name", "dates"], [], 5),
        ],
    },
}

CASES = {
    "onboarding": [
        {"id": "n-101", "label": "Priya N., engineer, Toronto", "values": {"name": "Priya N.", "start_date": "2027-01-11", "team": "Platform", "level": "L4", "location": "Toronto",
                                                                            "salary": "145000", "date_of_birth": "1994-03-02", "national_id": "000-000-000"}},
        {"id": "n-102", "label": "Sam O., designer, start date missing", "values": {"name": "Sam O.", "team": "Design", "level": "L3", "location": "Austin",
                                                                                   "salary": "128000", "date_of_birth": "1990-07-19", "national_id": "000-00-0000"}},
    ],
    "background-check": [
        {"id": "b-201", "label": "Lee K., result clear", "values": {"name": "Lee K.", "date_of_birth": "1988-11-30", "national_id": "000-00-0000", "consent_signed": "yes", "check_status": "clear"}},
        {"id": "b-202", "label": "Ana R., result needs review", "values": {"name": "Ana R.", "date_of_birth": "1992-05-14", "national_id": "000-00-0000", "consent_signed": "yes",
                                                                          "check_status": "consider", "check_report": "Record found, county court, 2016"}},
        {"id": "b-203", "label": "Jo M., consent not signed", "values": {"name": "Jo M.", "date_of_birth": "1997-01-08", "national_id": "000-00-0000", "check_status": "not ordered"}},
    ],
    "leave": [
        {"id": "l-301", "label": "Dana W., five days vacation", "values": {"employee_id": "E-0412", "name": "Dana W.", "dates": "Jan 18 to 22", "leave_type": "vacation",
                                                                              "leave_balance": "11", "salary": "118000"}},
        {"id": "l-302", "label": "Ravi S., medical leave", "values": {"employee_id": "E-0277", "name": "Ravi S.", "dates": "from Feb 1", "leave_type": "medical", "leave_balance": "6",
                                                                     "medical_note": "Note from a clinic", "salary": "132000"}},
    ],
}
