# Claims, for the reviewer

- "The verdict comes from code." | src/canary/judge.py:81 | read in code; tests/test_core.py; live app verdicts appear before the change record
- "It triggers when its share is more than twice the old version's, and approving anything else is refused." | src/canary/judge.py:50 | live app, mTLS sample: approve promote refused with "cannot be overridden"
- "If the old version leaks at half that rate or more, the gate does not fire." | src/canary/judge.py:50 | read in code: status is fail only when rate_c > 2 * rate_b
- "Apply is refused until a decision is approved." | src/canary/session.py:59 | session.apply raises unless status is approved (tests/test_api.py)
- "**Eval:** six causes with 30 seeds each, labelled from how each window was built." | src/canary/evaluate.py:14 | python -m canary.evaluate
- "The judge run over 180 generated windows, by cause" | src/canary/evaluate.py:14 | 6 causes times range(1, 31)
- "A wrong sentence can pass: one live record called extra CPU time extra latency." | src/canary/llm.py:46 | live app, CPU sample record was shown
- "A rollback cannot be turned into a promotion." | src/canary/session.py:50 | live app: promote refused on the bad-migration sample

## Not run

None of the Try it steps. All were done on the live address with a browser.
The commands were run on a copy of the folder with Python 3.13.
The check ran with --no-net: github.com pages answer 403 from this session.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing kept that was not tried or read in the code.
