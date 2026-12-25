# Claims

- "Code recomputes the model's answer." | src/gate/domain.py:73 | stub gateway: matching answer, prose around it, extra fields, float total, reordered ids accepted; missing list rejected
- "The app reads the reply from its first opening brace to its last closing brace." | src/gate/engine.py:18 | second reader: a note in braces before a right answer gave "No usable model answer"
- "The page has its own answer to fall back on." | src/gate/engine.py:44 | stub gateway with no JSON, broken JSON, offline tier: code's answer with a note; null text and nested list raised TypeError
- "On the three cases that need a credit, if no gateway is set, the call fails, the gateway replies from its offline tier, or the text has no braces, you get the code's answer and a note saying why." | src/gate/engine.py:40 | as above; the no-change case returns before the model step
- "Approving moves no money." | src/gate/api.py:94 | approved in the browser: audit row added; second reader decided a run from another address
- "Each event is priced at its own time." | src/gate/domain.py:19 | ran the rate-change case in the browser: expected 25000, credit 2000
- "The first event on an idempotency key is the one that counts." | src/gate/domain.py:60 | domain.truth on a failed first try and a good retry: duplicates ['b'], non_billable ['a'], expected 0
- "Four prepared usage windows, with what the billing job charged for each event" | src/gate/domain.py:36 | counted the four cases in the browser
- "Five hand-made wrong answers, to see each one rejected" | src/gate/domain.py:108 | pytest rejects all five; eval shows 9/9
- "Choose New rate applied to old usage and press Run it. The window was billed at the later price, so 2000 micro-credits come back." | src/gate/domain.py:40 | ran in the browser: 27000 billed, 25000 expected, 2000 back
- "The window was billed at the later price, so 2000 micro-credits come back." | src/gate/domain.py:40 | ran in the browser: 27000 billed, 25000 expected
- "Events u3 and u5 are flagged as duplicates, and the result is a credit of 12300 micro-credits." | src/gate/domain.py:56 | ran in the browser: 31800 - 19500 = 12300

- "The answer is rejected: it says 27000 where the code gets 25000." | src/gate/domain.py:116 | POST /api/bad-proposals latest-rate: expected total rejected, 25000 recomputed

- "An answer that differs from the code's in either list or either total is not shown as the proposal." | src/gate/domain.py:93 | stub gateway: missing list rejected; bad proposals with wrong lists and totals rejected

## Not run

- The live address: this session's network refuses the host. The Try it steps were run on a local server with a headless browser.
- A real model gateway: a local stub stood in for it.

## Pictures

pending

## Unsure

none
