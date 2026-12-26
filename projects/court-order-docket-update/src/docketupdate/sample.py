"""One invented matter and three invented orders."""
from datetime import date

TODAY = date(2027, 1, 11)
MATTER = "Arden v. Colfax Freight Lines (invented), No. 2:26-cv-00417"


def _e(id, name, key, kind, day=None, source="", **rule):
    return {"id": id, "name": name, "key": key, "kind": kind, "date": day, "source": source, "anchor": "", "days": None,
            "direction": "", "mail": False, "trigger": None, "done": False, "off": False} | rule


SO = "Scheduling Order, ECF 24"
DOCKET = [
    _e("initial", "Initial disclosures", "initial", "order", "2026-10-16", f"{SO} ¶ 1", done=True),
    _e("expert", "Expert disclosures", "expert", "order", "2027-01-19", f"{SO} ¶ 3"),
    _e("answers", "Answers to interrogatories", "answers", "service", "2027-01-22", "Rule 33(b)(2)",
       trigger="2026-12-18", days=30, direction="after", mail=True),
    _e("driver", "Deposition of the driver", "driver", "agreed", "2027-02-04", "Agreed by counsel, Dec 22"),
    _e("written", "Last day to serve written discovery", "written", "rule", "2027-02-10", "Rules 33(b)(2), 34(b)(2)(A)",
       anchor="close", days=30, direction="before"),
    _e("rebuttal", "Rebuttal expert disclosures", "rebuttal", "rule", "2027-02-18", "Rule 26(a)(2)(D)(ii)",
       anchor="expert", days=30, direction="after"),
    _e("close", "Discovery closes", "discovery_close", "order", "2027-03-12", f"{SO} ¶ 4"),
    _e("dispositive", "Dispositive motions", "dispositive", "order", "2027-04-02", f"{SO} ¶ 6"),
    _e("disclosures", "Pretrial disclosures", "pretrial_disclosures", "rule", "2027-04-16", "Rule 26(a)(3)(B)",
       anchor="trial", days=30, direction="before"),
    _e("objections", "Objections to pretrial disclosures", "objections", "rule", "2027-04-30", "Rule 26(a)(3)(B)",
       anchor="disclosures", days=14, direction="after"),
    _e("offer", "Last day for an offer of judgment", "offer", "rule", "2027-05-03", "Rule 68(a)",
       anchor="trial", days=14, direction="before"),
    _e("pretrial", "Final pretrial conference", "final_pretrial", "order", "2027-05-03", f"{SO} ¶ 8"),
    _e("trial", "Trial", "trial", "order", "2027-05-17", f"{SO} ¶ 9"),
]

ORDERS = [
    {"id": "continued", "title": "Trial moved, the rest left alone", "text": """ORDER ON JOINT MOTION TO CONTINUE

The joint motion to continue the trial (ECF No. 41) is GRANTED IN PART.

1. Jury trial, currently set for May 17, 2027, is continued to September 20, 2027 at 9:00 a.m.

2. The final pretrial conference is reset to September 8, 2027 at 10:00 a.m.

3. The close of discovery is extended to Friday, June 12, 2027.

4. All other deadlines in the Scheduling Order (ECF No. 24) remain in effect.

Dated: January 8, 2027"""},
    {"id": "extended", "title": "Everything extended by 60 days", "text": """ORDER EXTENDING DEADLINES

For good cause shown, all remaining deadlines in the Scheduling Order (ECF No. 24) are extended by sixty (60) days.

Motions in limine are due 21 days before trial.

Dated: January 8, 2027"""},
    {"id": "stayed", "title": "Case stayed", "text": """ORDER STAYING CASE

This action is STAYED pending the outcome of arbitration. All deadlines are VACATED.

The parties shall file a joint status report by March 26, 2027.

Dated: January 8, 2027"""},
]

# What a careless model could answer for the first order. Used by the button that shows the checks at work.
WRONG_READING = [
    {"action": "set", "key": "trial", "date": "2027-09-20", "quote": "is continued to September 20, 2027"},
    {"action": "set", "key": "final_pretrial", "date": "2027-09-08",
     "quote": "The final pretrial conference is reset to September 8, 2027"},
    {"action": "set", "key": "expert", "date": "2027-09-20", "quote": "is continued to September 20, 2027"},
    {"action": "set", "key": "discovery_close", "date": "2027-07-12",
     "quote": "The close of discovery is extended to Friday, June 12, 2027"},
    {"action": "set", "key": "dispositive", "date": "2027-07-23",
     "quote": "Dispositive motions shall be filed by July 23, 2027"},
]
