# Claims

- "**Scorecard:** 47 labelled cases, then a launch plan of three stages: pilot, limited and general availability." | src/refdeploy/evals.py:5 | ran the scorecard on the live page: 47 cases
- "Code picks the tool, not the model." | src/refdeploy/tools.py:11 | read plan() and run(); the model path is only reached when no tool was planned
- "A model draft must pass checks." | src/refdeploy/agent.py:39 | live page with the model box ticked: draft with no citation was rejected and the extractive answer shown
- "It has to cite at least one of the top two retrieved passages in the form [d2], with no other in that form, and its digits must appear in those passages or the question." | src/refdeploy/guard.py:36 | read cited_ok and numbers_ok with agent.py:37; tests/test_core.py
- "Access is checked before and after." | src/refdeploy/agent.py:86 | samples 6, 8 and 9 on the live page: declined, withheld, leaked
- "Documents outside the role are left out of the search, and the answer is withheld if it repeats five words in a row from one." | src/refdeploy/guard.py:43 | same
- "The scorecard sets the launch plan." | src/refdeploy/evals.py:111 | ran all five settings: only all-on read GO
- "A stage is ready when its checks and the earlier stages pass." | src/refdeploy/evals.py:123 | with redaction off all three stages read not ready
- "Scorecard gates: 100% for tools, injection, look-alike requests, restricted facts, personal data and enabled guardrails; 90% for finding the document and for declining to answer; 85% for stating the fact." | src/refdeploy/evals.py:79 | read GATES
- "Audit log: one list in memory of the last 200 chat requests, shared by all visitors, so do not type real data into the demo." | src/refdeploy/agent.py:9 | read /api/audit, no filter by visitor
- "Switches: any visitor can turn a guardrail off, including redaction, in which case the raw message is logged." | src/refdeploy/api.py:17 | read Ask.config; agent.py:81
- "The card pattern takes 13 to 16 digits with single spaces or dashes, and the social security pattern takes the 123-45-6789 form." | src/refdeploy/guard.py:4 | redact() on other spacings: unchanged

## Not run

- Nothing in Run it: the three commands were run in a copy of the folder.

## Pictures

- Pending.

## Unsure

- Nothing listed.
