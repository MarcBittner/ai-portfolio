# Claims

- "Code decides what counts as a violation." | src/swarm/policy.py:41 | pytest (test_policy_rules) passed
- "Four rules define duplicate charges, split purchases, restricted merchants and meals over the cap." | src/swarm/policy.py:12 | read find_violations; test_policy_rules passed
- "Each score compares a strategy with their output." | src/swarm/orchestrator.py:86 | ran all four strategies; tp, fp and fn come from the rule output
- "The swarm is a simulation, and it reads the answer key." | src/swarm/agents.py:65 | read run_agent and verify: both take the answer key
- "A real violation is found only if one slice holds the proof." | src/swarm/agents.py:67 | test_agent_is_reproducible_and_blind_to_split_evidence passed
- "Splitting by employee keeps their lines together, up to 70 lines; a longer history is cut." | src/swarm/orchestrator.py:42 | seeds 7 and 11 have employees with 71 lines; read shards()
- "The full strategy stops on a written rule." | src/swarm/orchestrator.py:119 | ran routed on seed 7: stopped after wave 5 of 8
- "Precision falls to 0.289, and most duplicate charges and split purchases are missed." | src/swarm/orchestrator.py:35 | live page and local run: precision 0.289, 8 of 40 duplicates, 4 of 34 split purchases
- "Open the page. It runs the fourth strategy on 6,329 expense lines." | src/swarm/data.py:20 | live page and /health: 6,329 records for seed 7
- "You see precision (how many flags are right), recall (how many violations were found) and \"stopped early after wave 5\"." | src/swarm/orchestrator.py:86 | live page
- "Averages four strategies over three ledgers and applies pass checks" | src/swarm/evaluate.py:16 | pressed Compare on the live page
- "`asyncio`, at most 64 agents at a time in a wave" | src/swarm/orchestrator.py:14 | read fan_out
- "Compare all strategies" | src/swarm/evaluate.py:16 | the live page section of that name ran all four strategies in the code's list
- "The ledger, people and merchants are invented." | src/swarm/data.py:1 | read the generator

## Not run

- `python -m swarm.evaluate` was run in a copy of the folder; its report matched `eval-report.md` except a trailing blank line.
- The Run it block was run in a copy on Python 3.13, not 3.11.

## Pictures

Pending: a script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

None.
