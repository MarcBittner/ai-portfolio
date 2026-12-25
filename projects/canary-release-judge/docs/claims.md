# Claims in the README

- "The verdict comes from code, and the model writes the record." | src/canary/judge.py:70 | read judge(): no model call; verdicts were the same with and without a gateway
- "The part of a model reply that is shown must contain the verdict word, even inside a longer word, and no digits missing from the facts, or a template is shown." | src/canary/llm.py:51 | stand-in replies "Ship it." and "Promote with 7777 errors." were replaced
- "A leak record must also quote the computed finding." | src/canary/llm.py:61 | read contradicts()
- "The check is a text match, so "Do not promote" passes for a promote verdict." | src/canary/llm.py:46 | stand-in reply "Do not promote this release." was shown as grounded
- "The new version is compared with the old one." | src/canary/judge.py:70 | read judge(): both windows cover the same minutes
- "When the old version burns its error budget at more than 6 times the allowed rate, the verdict is hold." | src/canary/judge.py:14 | custom window with a 4% error baseline: hold
- "That also holds back a rollback when the new version is far worse, unless the leak gate fires." | src/canary/judge.py:70 | same window with 50% canary errors (burn 100x): still hold
- "A small sample does not promote." | src/canary/judge.py:11 | sample with 40 canary requests: hold
- "Under 600 requests on the new version the best result is hold." | src/canary/judge.py:11 | read the decision order
- "Errors or latency can force a rollback from 150 requests, and below that only the leak gate can." | src/canary/judge.py:12 | custom window with 100 canary requests and 80% errors: hold
- "A leak of personal data cannot be overridden." | src/canary/session.py:49 | approving promote on the leak sample gave the refusal on the live page
- "The gate fires when the new version has a redaction miss and more than twice the old version's miss rate, and then only a rollback can be approved." | src/canary/judge.py:50 | custom window with misses on both, baseline higher: promote
- "If the old version leaks at a similar rate, the gate stays quiet." | src/canary/judge.py:50 | same run
- "Apply needs an approval first." | src/canary/session.py:59 | POST /api/apply before approval gave 409
- "Going against the verdict needs a reason of at least 15 characters." | src/canary/session.py:52 | reason "short" gave 422
- "A rollback verdict cannot be approved as a promotion." | src/canary/session.py:37 | bad-migration: promote with a long reason gave 403
- "The approver's name is typed and not verified, and judging again starts a new log." | src/canary/session.py:37 | read approve() and do_judge()
- "Press **Clean release**. The verdict is promote and no check fails." | src/canary/judge.py:70 | live page: promote, error rate "warn", no "fail"
- "Press **Prompt change doubles token use**." | src/canary/data.py:17 | live page: ratio 2.29x
- "Open **Rollback runbook**: it says to ship a forward fix, and the timeline shows detection at minute 3 of 10." | src/canary/runbook.py:25 | live page
- "Privacy: the gateway receives the verdict facts, including text from your own window's change fields and service name, plus an address from the request in x-visitor-id." | src/canary/llm.py:80 | read facts_text() and the request headers
- "A badly shaped window or model reply can cause a server error." | src/canary/judge.py:116 | "change": "x" gave HTTP 500, and a model reply with null content gave HTTP 500
- "Limits: request bodies declared over 40 KB are refused, and each judged release allows 20 change records." | src/canary/api.py:17 | 40001 bytes gave 413
- "Evaluation: six causes, 30 seeds each." | src/canary/evaluate.py:16 | python -m canary.evaluate: 180 windows
- "It exits with an error if rollback recall drops below 1.0, any clean or hold case rolls back, or accuracy drops below 0.95." | src/canary/evaluate.py:17 | read FLOORS; run exited 0

## Not run

- The Run it commands were run in a copy of the project folder outside the repository, with a different port.
- `docker build`: the README prints no Docker command.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
