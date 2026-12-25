# Claims behind the README

- "Code decides the score." | src/claimsdesk/risk.py:98 | read the note of every seed claim with the rules reader and a fake gateway; points matched the rubric table.
- "A model signal needs a quote." | src/claimsdesk/insights.py:53 | fake gateway replies: invented quote and unknown code rejected; "surgery expected" and a differently spaced and cased quote accepted for CLM-2036.
- "Some identifiers are masked before the model sees the note." | src/claimsdesk/privacy.py:12 | redact(): dashed SSN, email, 555-0187 masked; "123 45 6789", "5550187", a +44 number and a name passed.
- "Note reads from the two reader buttons, saved decisions, and queued and completed jobs go into a hash-chained log." | src/claimsdesk/workflow.py:122 | live page showed claim.note_read, integration.queued, integration.completed, claim.decision and "chain verified"; `python -m claimsdesk.evaluate` detects a changed entry.
- "Unless its note was read since the last restart, its score is 57, in the middle of three bands." | src/claimsdesk/risk.py:98 | live page, CLM-2044: 57, Elevated.
- "The reader panel shows the score going from 57 to 83, with a quoted sentence for each accepted signal." | src/claimsdesk/insights.py:40 | live page, Rules only on CLM-2044: 57 to 83, three quoted sentences.

## Not run
- "Read note with AI" was run on the live page only (on CLM-2041), and locally against a fake gateway.
- The HTTP 200 message on a second visit was not seen on the page; it was run through tests/test_api.py.

## Pictures
pending (docs/main.webp and docs/after.webp are added by a script).

## Unsure
- none
