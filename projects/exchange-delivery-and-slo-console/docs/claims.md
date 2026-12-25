# Claims and where they come from

- "Code decides the outcome, and the model only rewords it." | src/exdelivery/api.py:138 | read narrate(): it returns text only
- "The **Explain with model** button sends facts the code computed." | src/exdelivery/llm.py:40 | pressed the button with no gateway set; read the three facts builders
- "A reply is turned down if it is over 600 characters, holds plain digits that are not in the facts, or uses a word on a short blame list." | src/exdelivery/llm.py:37 | pytest test_llm_grounding_rejects_new_numbers_and_blame passed
- "Limit: numbers written as words pass, the blame list is easy to get around, the meaning is not checked, and a reply of an unexpected shape can end in a server error." | src/exdelivery/llm.py:79 | stubbed replies: "three hundred orders" was shown, a reply with no choices raised IndexError
- "Each agent step carries an evidence link." | src/exdelivery/tools.py:76 | asked for every step's evidence on all 35 incidents, 0 summaries differed
- "The link runs a read-only function for that evidence again." | src/exdelivery/tools.py:76 | same run
- "The agent can end with no action or no cause." | src/exdelivery/agent.py:84 | false_alarm-1 gave no_action, unknown_slowdown-1 gave inconclusive
- "An unexplained slowdown ends as inconclusive, because no cause scores 0.7 or more." | src/exdelivery/agent.py:84 | best score 0.6
- "A proposed action needs a name before it runs." | src/exdelivery/actions.py:56 | empty name gave 422, then a name ran it
- "The server refuses a name under two characters and, while it holds that browser session, a second decision on the same action." | src/exdelivery/actions.py:56 | "a" and " a " gave 422; pytest covers the second decision
- "Limit: the name is not checked against anyone, two dots pass, nothing verifies the hashes, and the log is lost on restart." | src/exdelivery/actions.py:52 | ".." was accepted; searched the code for a check of the hashes, none
- "A release rolls back at the first stage that fails a speed or error check." | src/exdelivery/rollout.py:64 | pytest passed; 5% and 25% breaches seen in Chromium
- "The screen counts 4,000 orders exposed at the failing stage, against 280,000 for a release to everyone undone by hand." | src/exdelivery/rollout.py:15 | read on screen in Chromium
- "**Eval:** `python -m exdelivery.evaluate` runs 35 generated incidents (7 kinds, 5 of each), the rollouts and two plan reviews, then rewrites `eval-report.md`." | src/exdelivery/evaluate.py:18 | /api/eval answered 35 cases, passed

- "Limit: some checks also read a series that is not linked, and the link follows the incident picked in the list." | src/exdelivery/agent.py:40 | a second reader saw another incident's data after changing the list without pressing Investigate
- "Limit: too few orders to judge does not stop a release, and the figures come from made-up curves with noise." | src/exdelivery/rollout.py:46 | a second reader lowered the order rate in memory: the stage was marked hold and promoted

## Not run

- The Try it steps on the live address: this session's network refuses that host. All five were run in Chromium against a local server with no model set.
- `python -m exdelivery.evaluate`: it rewrites a tracked file outside docs. The same scoring ran through the tests and /api/eval.
- A real model: none is reachable here.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later.

## Unsure

- None.
