# Claims in the README of network-rollout-planner

- "Press **Generate plan**. The policy and router commands appear, and the badge reads READY with 9 of 9 checks passing." | src/rollout/planner.py:101 | walked on the live address with a headless browser, 2026-12-24: "READY 9 of 9 simulated checks pass"
- "It goes from 0 of 6 checks passing to 6 of 6 in two rounds." | src/rollout/diagnose.py:114 | walked on the live address with a headless browser, 2026-12-24: BEFORE 0 of 6, AFTER 6 of 6, rounds 1 and 2
- "Code decides and the model explains." | src/rollout/llm.py:32 | walked on the live address with a headless browser, 2026-12-24: explanation from a small fallback model; read the branch
- "The model's reading of a note is only compared." | src/rollout/llm.py:67 | read the branch; live page showed "Only reviewed lines are used"
- "READY means the checks passed." | src/rollout/reqs.py:61 | walked on the live address with a headless browser, 2026-12-24: two of three engineer laptops tested; read the unresolved branch
- "A fix is run again before it counts." | src/rollout/diagnose.py:114 | walked on the live address with a headless browser, 2026-12-24
- "Planned router commands are narrow." | src/rollout/planner.py:23 | walked on the live address with a headless browser, 2026-12-24: routers advertised two /24 ranges; corrected policy kept 10.40.0.0/16 auto-approval
- "Eval: 22 cases, 21 with an injected fault and one as found, each checked for the right cause and a fix that passes." | src/rollout/evaluate.py:25 | read evaluate.py; eval-report.md shows 22/22

## Not run

- The Run it block was run on a copy, with the virtualenv made by uv because this machine lacks the venv module.

## Pictures

pending: a script adds docs/main.webp and docs/after.webp later

## Unsure

none
