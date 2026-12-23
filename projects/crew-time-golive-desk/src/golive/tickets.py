"""Escalated tickets: the evidence a specialist reads and the ways to fix each one."""

from . import core, data


def build() -> list[dict]:
    ana = data.PUNCHES["Ana Reyes"]
    now, expected = core.pay(ana, 38.0, False), core.pay(ana, 38.0, True)
    cal = data.PUNCHES["Cal Novak"]
    synced = list(cal)
    synced[data.OFFLINE_PUNCH["day"]] = data.OFFLINE_PUNCH["hours"]
    cal_now, cal_after = core.pay(cal, 22.0, True), core.pay(synced, 22.0, True)
    return [
        {
            "id": "T-1041",
            "subject": "Ana's overtime is short on the payroll export",
            "question": "Why is daily overtime missing for my California crew?",
            "bot": "No help article matched. Sent to a person.",
            "evidence": [
                f"Clocked hours Mon to Fri: {', '.join(f'{h:g}' for h in ana)} ({sum(ana):g} total).",
                "Company setting: overtime after 40 hours a week only.",
                f"Exported: {now['regular']:g} regular, {now['overtime']:g} overtime, ${now['gross']:,.2f}.",
                (f"With the daily rule over 8 hours: {expected['regular']:g} regular, "
                 f"{expected['overtime']:g} overtime, ${expected['gross']:,.2f}."),
            ],
            "options": [
                {"id": "rule", "label": "Turn on daily overtime for this company",
                 "effect": f"Adds ${expected['gross'] - now['gross']:,.2f} for Ana and fixes future weeks. "
                 "Confirm the crew's state with the client first."},
                {"id": "manual", "label": "Adjust this week's export by hand",
                 "effect": "Pays this week correctly. The same gap returns next week."},
            ],
            "article": {
                "title": "Daily overtime for California crews",
                "keywords": ["daily", "overtime", "california", "crew", "missing", "payroll"],
                "body": "Overtime is weekly by default. An admin turns on the daily rule under Settings, Overtime, "
                "then re-runs the export.",
            },
            "feedback": "Setup should ask for the work state and suggest the daily overtime rule.",
        },
        {
            "id": "T-1042",
            "subject": "Cal's Tuesday hours are gone",
            "question": "Tuesday hours disappeared for one worker, where are they?",
            "bot": "Offline article shown. Client replied that it did not help.",
            "evidence": [
                "Server has no punch for Cal Novak on Tuesday.",
                f"Phone log shows {data.OFFLINE_PUNCH['hours']:g} hours saved offline and never sent.",
                f"Exported gross ${cal_now['gross']:,.2f}. With Tuesday: ${cal_after['gross']:,.2f}.",
            ],
            "options": [
                {"id": "sync", "label": "Have Cal open the app on Wi-Fi to send the saved punch",
                 "effect": "Keeps the original time and location record. Needs the worker before payroll closes."},
                {"id": "manual", "label": "Supervisor adds the hours by hand",
                 "effect": "Fast, but the record loses GPS proof and is marked as edited."},
            ],
            "article": {
                "title": "Hours saved on a phone that never arrived",
                "keywords": ["hours", "disappeared", "missing", "tuesday", "worker", "saved", "phone"],
                "body": "Open the app on Wi-Fi and wait for the sync mark. Do not reinstall first: "
                "unsent punches are stored on the phone.",
            },
            "feedback": "Warn the worker and supervisor when a punch stays unsent for a day.",
        },
        {
            "id": "T-1043",
            "subject": "Accounting import rejects job cost codes",
            "question": "Accounting says cost code not found during import",
            "bot": "No help article matched. Sent to a person.",
            "evidence": [
                "Rejected line: code 'ELEC-ROUGH ' on Harbor Clinic.",
                "The code list holds 'ELEC-ROUGH' with no trailing space.",
                "The space came in with the client's old spreadsheet.",
            ],
            "options": [
                {"id": "trim", "label": "Trim the code on the employee record and re-export",
                 "effect": "Fixes this file. Another spreadsheet import could bring the space back."},
                {"id": "eng", "label": "Trim now and ask engineering to trim on import",
                 "effect": "Fixes this file and every later import. Goes to the engineering queue."},
            ],
            "article": {
                "title": "Cost code not found in accounting",
                "keywords": ["cost", "code", "found", "accounting", "import", "rejected"],
                "body": "Check for extra spaces or a code missing in accounting. Edit the code, then re-export.",
            },
            "feedback": "Trim spaces from cost codes when a spreadsheet is imported.",
        },
    ]
