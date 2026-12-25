# Claims

- "It shows 7 open findings, 3 of them past their deadline, and says what to ask leadership for." | src/secdesk/core.py:130 | live page, pressed Reset sample data: Open findings 7, Past deadline 3, brief ending in an Ask line
- "The text above changes to say the plan covers every open finding." | src/secdesk/core.py:136 | live page, slider set to 40: brief ended 'The plan covers every open finding.'
- "The ranking takes the best remaining ratio and skips what no longer fits." | src/secdesk/core.py:108 | read the loop
- "It is not always the best mix: on the sample data as loaded, with 14 weeks it covers 98 exposure points where another pick would cover 120." | src/secdesk/core.py:99 | script compared desk.plan(cap) with every subset of investments: at 14 weeks greedy 98, best 120
- "Known formats of personal data and secrets are masked before sending." | src/secdesk/triage.py:12 | redact() on sample strings: 'Bearer abc' masked; 'bearer abc', 'name: Jordan Pike', 'AKIA1234' unchanged; live page showed [email] and [secret] for PT-101
- "The proposal changes nothing on the finding until an engineer accepts it." | src/secdesk/triage.py:88 | stub model rating PT-101 low: severity stayed critical after drafting and after a refused accept; became low after accept with a note
- "Code checks each proposal for the quoted evidence word for word in the sent text and for a severity below the current one." | src/secdesk/triage.py:77 | stub reply with quote 'a' and severity low: results pass, fail, pass (third check: matched formats in the reply)
- "On a finding neither closed nor risk-accepted, a 15-character note accepts a failed check, and a lower severity then applies." | src/secdesk/triage.py:115 | accept without note refused; 15 characters gave 200 and severity low; accept-risk on PT-101 then gave 200
- "A fix is not closure." | src/secdesk/core.py:72 | live page: retest by S. Haddad refused after S. Haddad shipped; External tester closed it
- "Accepting a risk is limited." | src/secdesk/core.py:84 | live page: Security director refused; TestClient: days 91 refused; pytest: critical refused
- "Only two business roles can, with a reason, for up to 90 days, and not while the finding is rated critical." | src/secdesk/core.py:84 | same as above; RISK_OWNERS has two names
- "Lists recent steps with the name logged for each, newest first" | src/secdesk/core.py:25 | read record(); live page Decision record
- "Some failures give a server error instead, such as null message content." | src/secdesk/triage.py:69 | stub endpoint with content null gave 500
- "With no endpoint set, or when the call times out, returns an error status or gets a message with no JSON object in it, the playbook answers and the page says so." | src/secdesk/triage.py:69 | stub reply 'not json' gave the playbook source line; pytest covers no endpoint; timeout and error status read from the except branches

## Not run

- A call that times out was not produced; it was read in the code.
- The server was started from a fresh copy on another port, not 8080. The Try it steps ran on the live address.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing left.
