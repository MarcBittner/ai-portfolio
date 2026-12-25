# Claims

- "Code decides what goes to a person." | src/gadesk/pipeline.py:39 | decide() run for T01, T18, T11, T14, T10; T10 (12,900) was rejected as a duplicate automatically; a price_dispute with variance -50% returned auto
- "Bank wording sends an email to a person." | src/gadesk/pipeline.py:45 | TRIPWIRE missed "We moved to a different account"; with bank_tripwire false the eval handled T18 automatically
- "The eval gate reports GO or BLOCKED." | src/gadesk/evaluate.py:51 | ran both presets in the local page: GO, then BLOCKED; read api.run_month, which does not look at the eval
- "An edited log entry is detected." | src/gadesk/audit.py:25 | verify, tamper, verify in the local page: broken at the edited entry; verify of a log with its last entry removed returned ok
- "The kickoff notes become baselines, proposed targets, one wish flagged as not measurable, and two open questions." | src/gadesk/backwards.py:40 | pressed Write the plan: note n7 flagged, model-outage and on-call open
- "Of 25 emails, 13 are handled automatically and 12 wait." | tests/test_api.py:19 | pressed Run the month in the local page
- "T14, 0.77% but $300, is not." | src/gadesk/pipeline.py:56 | pressed T14 in the local page: variance 0.77% / $300.0
- "Pulls baselines from eight notes and lists what they do not answer" | src/gadesk/data.py:98 | counted NOTES
- "Three actions are automatic: answering a status question, rejecting a confirmed duplicate, and approving a price inside 2% and $50 and not over the limit." | src/gadesk/pipeline.py:56 | read every return in decide()
- "It needs 85% intent and action accuracy and zero costly errors on 25 labelled emails." | src/gadesk/evaluate.py:12 | ./run.sh eval
- "Its line that anything over the limit is never automatic is wrong for status answers and duplicates." | src/gadesk/review.py:43 | T10 for 12,900 was handled automatically

## Not run

- The live address: this session's network refuses the host. The Try it steps were done on a local run.
- ./run.sh serve was not run; the same uvicorn app was served on another port.
- A real model gateway: the tests use a stub.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing.
