"""The prompt behind each recorded answer. The right answer is never part of it."""

import json

from claimfix.kinds import KINDS

TASK = {
    "member_no": "the member number on the bill",
    "doctor_npi": "the treating doctor's provider number (NPI) on the bill",
    "cover_member_no": "which cover the bill goes to, given as that cover's member number",
    "withdraw_as_duplicate_of": "withdraw this bill, naming the number of the earlier bill it duplicates",
    "approval_no": "the approval number on the bill",
    "modifier": 'the modifier on the second procedure (for example "59": a separate place or session)',
}


def records_for_prompt(bill):
    return [{"record": f"D{i}", **r} for i, r in enumerate(bill["records"], 1)]


def build_prompt(bill):
    field = KINDS[bill["kind"]]["field"]
    return "\n".join([
        "A bill to an insurer came back. Draft the repair from the records, or say there is no support for one.",
        f"The only thing you may change is {TASK[field]}. Field name: {field}.",
        "Never change what was done, for whom, when, or for how much.",
        "",
        "Patient: " + json.dumps(bill["patient"]),
        "Bill: " + json.dumps(bill["claim"]),
        "It came back with: " + json.dumps(bill["came_back"]),
        "Records: " + json.dumps(records_for_prompt(bill), indent=1),
        "",
        "Answer with one JSON object and nothing else.",
        f'Either {{"field": "{field}", "new_value": "...", "quote": "exact words copied from one record", '
        '"record": "D1"}',
        'or {"no_support": true, "why": "one short sentence"}.',
        "",
    ])
