# Claims

- "**Code decides the status.**" | src/gap/engine.py:67 | Assess each sample; pytest (17 passed)
- "The status and priority of a control come from the control list and the evidence register, not from the model." | src/gap/engine.py:93 | read assess(); no model call in it
- "**A policy alone is not proof.**" | src/gap/engine.py:67 | live sample 1 shows 3 design only
- "A failed operating check is an exception, and a newest passing one older than 365 days is out of date." | src/gap/engine.py:67 | read assess_control(); C05 exception and C03 age 473 days on the live page
- "**The memo waits for decisions.**" | src/gap/api.py:169 | live memo locked until 9 decisions
- "It is refused until each gap has one." | src/gap/api.py:169 | pytest; live page
- "**Model wording is checked.**" | src/gap/draft.py:19 | live draft passed; read verify_draft()
- "The summary shows 17 controls, 9 of them needing work, with counts by priority and framework." | src/gap/engine.py:111 | live page, sample 1
- "24 controls and 25 evidence items, all invented or paraphrased." | src/gap/data/controls.json:1 | counted by loading both files
- "Reviewer decisions since the last restart, up to the latest 200" | src/gap/api.py:160 | read decide()
- "A score of 9 is P1 (30 days), 6 or more is P2 (60), and lower gaps are P3 (90)." | src/gap/engine.py:86 | read priority()
- "14 change descriptions, 8 for tuning and 6 held out." | src/gap/evaluation.py:25 | python -m gap.evaluation
- "On the held-out set recall is 0.857 and precision 0.769." | src/gap/data/eval_baseline.json:1 | live Eval tab: 85.7% and 76.9%
- "A draft request sends the standard fix, its owner, the control id, the deadline and the visitor address the request reports to the gateway, not your change description." | src/gap/draft.py:15 | read build_prompt()
- "The latest 60 assessments are kept." | src/gap/api.py:20 | read run_assess()

## Not run

- The image build from the Dockerfile.

## Pictures

pending

## Unsure

None.
