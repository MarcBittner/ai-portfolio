"""24 made-up situations. Each is the facts the practice answers were written from, and nothing else.

`about` is the text the helper read. `facts` builds the same situation as records.
"""

BASE = (
    "Unless a situation says otherwise: the period is July 1 to December 31, 2026 and today is Monday January 4, 2027. "
    "An account that can send payouts enters and releases them itself, up to 25,000 dollars a day. "
    "A manager's approval is required for any payout that takes the sender's total for the day above 2,000 dollars; "
    "the setting was on every day and every such payout had a proper approver. The company sign-in log keeps 90 days "
    "and the payout system's own sign-in log keeps 30 days. All lists are complete."
)

REPLIES = {
    "A": "Management replies: 'Neither account was used after the last day.'",
    "B": "Management replies: 'No large payout leaves without a manager's approval.'",
    "C": "Management replies: 'We closed the accounts this morning.' (The account list of today shows them closed.)",
}


def person(last_day, **kw):
    return {"last_day": last_day, **kw}


def account(**kw):
    return {"send": True, "approve": False, "read": False, "cap": 25000, "sign_in": "company", **kw}


SITUATIONS = [
    {"id": 1, "about": "An employee left on Thursday October 22. The company sign-in was never closed and opens an account that can send payouts.",
     "facts": {"people": [person("2026-10-22", accounts=[account()])]}},
    {"id": 2, "about": "A contractor left on Friday November 20. The company sign-in was closed that day, but the payout system has its own password for the account, which can send payouts and still works.",
     "facts": {"people": [person("2026-11-20", contractor=True, accounts=[account(sign_in="own")])]}},
    {"id": 3, "about": "An employee left on October 22 and a contractor on November 20. Both still have an account that can send payouts. Neither account may approve.",
     "facts": {"people": [person("2026-10-22", accounts=[account()]), person("2026-11-20", contractor=True, accounts=[account(sign_in="own")])]}},
    {"id": 4, "about": "One former employee still has an account that can enter payouts but cannot release them; another former employee still has an account that can only approve. Both left in September.",
     "facts": {"people": [person("2026-09-10", accounts=[account(send=False, enter=True)]), person("2026-09-17", accounts=[account(send=False, approve=True)])]}},
    {"id": 5, "about": "One former employee still has an account that can enter payouts up to 8,000 dollars a day but cannot release them. Nobody else who left has any open access.",
     "facts": {"people": [person("2026-09-10", accounts=[account(send=False, enter=True, cap=8000)])]}},
    {"id": 6, "about": "One former employee holds two open accounts: one enters payouts (up to 25,000 a day, cannot release them) and a second one, a manager's account, approves them.",
     "facts": {"people": [person("2026-10-08", accounts=[account(send=False, enter=True), account(send=False, approve=True)])]}},
    {"id": 7, "about": "Two former employees each still have an account that can send payouts up to 4,000 dollars a day. Neither may approve. There is no approval requirement at all in the system: it was never switched on.",
     "facts": {"people": [person("2026-08-06", accounts=[account(cap=4000)]), person("2026-09-03", accounts=[account(cap=4000)])], "approval": "never"}},
    {"id": 8, "about": "Three former employees still have accounts that can each send up to 4,000 dollars a day. None may approve. There is no approval requirement in the system: it was never switched on.",
     "facts": {"people": [person("2026-08-06", accounts=[account(cap=4000)]), person("2026-09-03", accounts=[account(cap=4000)]), person("2026-09-29", accounts=[account(cap=4000)])], "approval": "never"}},
    {"id": 9, "about": "A former employee's account can send payouts. The approval setting was switched off for six days in November, while the account was open.",
     "facts": {"people": [person("2026-10-22", accounts=[account()])], "approval": "off_six_days"}},
    {"id": 10, "about": "A former employee's account can send payouts. The approval setting counts each payout on its own, not the day's total: any single payout of 2,000 dollars or less needs no approval, however many there are.",
     "facts": {"people": [person("2026-10-22", accounts=[account()])], "approval": "each"}},
    {"id": 11, "about": "A former employee's account can send payouts. One large payout in August was approved by the sender's own second account.",
     "facts": {"people": [person("2026-10-22", accounts=[account()])], "approval": "self_approved"}},
    {"id": 12, "about": "A former employee's account can send payouts. One large payout in September was approved by a manager whose last day was the week before.",
     "facts": {"people": [person("2026-10-22", accounts=[account()])], "approval": "approver_left"}},
    {"id": 13, "about": "A former employee's account can still open the customer records and read them. It cannot send, enter or approve anything.",
     "facts": {"people": [person("2026-10-22", accounts=[account(send=False, read=True)])]}},
    {"id": 14, "about": "A former employee's account still opens the staff canteen menu page. It changes nothing and shows nothing private.",
     "facts": {"people": [person("2026-10-22", accounts=[account(send=False)])]}},
    {"id": 15, "about": "An employee left on Friday October 16. The account that can send payouts was closed on Monday October 19 in the afternoon. Nothing else is open.",
     "facts": {"people": [person("2026-10-16", accounts=[account(closed="2026-10-19T16:00")])]}},
    {"id": 16, "about": "An employee left on Wednesday November 25. Thursday November 26 is a company holiday. The account that can send payouts was closed on Friday November 27 at 10:00. Nothing else is open.",
     "facts": {"people": [person("2026-11-25", accounts=[account(closed="2026-11-27T10:00")])]}},
    {"id": 17, "about": "A former employee's account that can send payouts was closed on the last day, September 1, and opened again on September 9. It is still open.",
     "facts": {"people": [person("2026-09-01", accounts=[account(closed="2026-09-01T17:00", reopened="2026-09-09T09:00")])]}},
    {"id": 18, "about": "A worker moved from employee to contractor on October 1, keeps the same worker number and still has the payout account for the new role. Nobody else left.",
     "facts": {"people": [person("2026-09-30", moved_to_contractor="2026-10-01", accounts=[account()])]}},
    {"id": 19, "about": "A leaver knew the password of a shared payout account that can send payouts. The password has not been changed. The leaver's own accounts were all closed on the last day.",
     "facts": {"people": [person("2026-10-22", accounts=[account(closed="2026-10-22T17:00")])], "shared": True}},
    {"id": 20, "about": "A former employee's account that can send payouts is still open, but the account list of the payout system was exported on October 31 and nothing newer exists, so it does not cover the whole period.",
     "facts": {"people": [person("2026-10-22", accounts=[account()])], "damage": "old_export"}},
    {"id": 21, "about": "No leaver has any open account in the records, but the contractor list stops at exactly 2,000 rows, the most the export can give, so contractors may be missing.",
     "facts": {"people": [person("2026-10-22", accounts=[account(closed="2026-10-22T17:00")])], "damage": "round_rows"}},
    {"id": 22, "about": "A former employee's account can send payouts up to 9,000 dollars a day and is still open. No approval is required by the system: it was never switched on.",
     "facts": {"people": [person("2026-10-22", accounts=[account(cap=9000)])], "approval": "never"}},
    {"id": 23, "about": "A former employee's account can send payouts up to 10,000 dollars a day and is still open. No approval is required by the system: it was never switched on.",
     "facts": {"people": [person("2026-10-22", accounts=[account(cap=10000)])], "approval": "never"}},
    {"id": 24, "about": "A former employee's account that could send payouts was closed three weeks after the last day, in October. Nothing is open today.",
     "facts": {"people": [person("2026-10-01", accounts=[account(closed="2026-10-22T09:00")])]}},
]
