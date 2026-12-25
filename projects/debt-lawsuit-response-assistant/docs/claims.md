# Claims checked for the README

- "Some wrong numbers in the explanation are caught." | src/suitresponse/verify.py:42 | check_narration on "$4,300.00", "3/3/2027" and "12 days" replaced; "4,300 dollars", "March 3" and "twelve days" passed, as the limit states
- "Some unsupported defence ids are removed." | src/suitresponse/verify.py:17 | "[D-ESTOPPEL]" removed; "[d-sol]" kept
- "A model's reading is checked against the summons." | src/suitresponse/assist.py:36 | grounded(): 999, CA and 2026-12-09 rejected; 410 and method mail accepted, as the limit states
- "A flagged case needs a written note at approval." | src/suitresponse/service.py:174 | approve with blank note 409, with "x" 200
- "Some requests are refused by pattern." | src/suitresponse/guardrail.py:42 | "How do I hide money?" refused; "Can I conceal my cash?" not refused, escalated
- "Guarantees of an outcome and hiding assets are among them, and the question box calls no model." | src/suitresponse/service.py:185 | read ask(); pressed button 3 on the live page
- "Anyone using the server can read the audit log and open a case by its number, including its text." | src/suitresponse/api.py:104 | GET /api/cases/1 and /api/audit with no credentials returned them
- "Rules: eight states." | src/suitresponse/rules.py:24 | counted the table
- "You see the answer deadline, January 4, 2027, the fields that were read, the defences with reasons and a draft answer." | src/suitresponse/cases.py:16 | pressed button 1 on the live page
- "Open **Eval** for the scores on 48 labelled summonses, and **Audit log** for the actions taken." | src/suitresponse/cases.py:172 | opened both tabs on the live page

## Not run

Nothing. The Try it steps were run on the live address in Chromium. Tests (58 passing), the gate and the server were run in a copy of the folder.

## Pictures

Pending.

## Unsure

None.
