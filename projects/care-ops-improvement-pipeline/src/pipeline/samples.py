def _steps(*rows):
    return [{"name": n, "minutes": m, "kind": k} for n, m, k in rows]


def _item(i, name, dept, data, stage, runs, days, steps, **more):
    base = {"id": i, "name": name, "department": dept, "data": data, "stage": stage, "runs_per_week": runs,
            "build_days": days, "steps": steps, "observed_with": "", "root_cause": "", "owner": "",
            "training_plan": "", "privacy_signoff": False, "target_percent": 30,
            "pilot": {"before": [], "after": [], "invited": 0, "weekly_users": 0,
                      "errors_before": 0, "errors_after": 0}}
    return {**base, **more}


SAMPLES = [
    _item("shift-notes", "Shift handover summary", "Care operations", "resident_health", "Design", 210, 8,
          _steps(("Read the last shift's notes", 7, "search"), ("Write the handover", 9, "draft"),
                 ("Decide what to watch tonight", 4, "judgement")),
          observed_with="Evening charge nurse", owner="Director of nursing",
          root_cause="Notes are spread over three places and the summary is rewritten from memory.",
          training_plan="Two shadowed shifts per charge nurse and a one-page card."),
    _item("applicants", "Applicant interview scheduling", "Talent acquisition", "staff", "Pilot", 60, 4,
          _steps(("Copy applicant details between systems", 6, "retype"), ("Write the invitation", 4, "draft"),
                 ("Wait and chase a reply", 5, "wait")),
          observed_with="Recruiting coordinator", owner="Talent lead", privacy_signoff=True,
          root_cause="The applicant system and the calendar do not share data.",
          training_plan="One 30-minute session and office hours in week one.",
          pilot={"before": [15, 17, 14, 16, 15, 18], "after": [8, 9, 7, 10, 8, 9], "invited": 6,
                 "weekly_users": 3, "errors_before": 2, "errors_after": 1}),
    _item("invoices", "Vendor invoice coding", "Finance", "business", "Validate", 140, 6,
          _steps(("Retype invoice fields", 5, "retype"), ("Find the account code", 3, "search"),
                 ("Approve or query", 2, "judgement")),
          observed_with="Accounts payable clerk", owner="Controller",
          root_cause="Invoices arrive as pictures and the code list lives in a separate file.",
          training_plan="Pair session, then a weekly review of exceptions.",
          pilot={"before": [10, 11, 9, 10, 12], "after": [5, 4, 6, 5, 5], "invited": 4, "weekly_users": 4,
                 "errors_before": 3, "errors_after": 1}),
    _item("portal", "Pharmacy portal refill check", "Care operations", "credentials", "Design", 35, 2,
          _steps(("Sign in with a shared password", 2, "retype"), ("Look up refill status", 6, "search")),
          observed_with="Wellness nurse", owner="Director of nursing",
          root_cause="The portal has one shared sign-in and no export.",
          training_plan="Short walkthrough."),
]
