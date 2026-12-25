# Claims checked for background-agent-workflows

- "A model only labels the ticket." | src/orchestrator/engine.py:193 | ran the engine against a stand-in gateway answering "docs" for T1: status done, area stayed backend
- "The tool calls come from a fixed plan for each request, and the area written into each request is used even when the model disagrees." | src/orchestrator/engine.py:207 | same stand-in run; detail read "model said docs; the rules disagree and win"
- "Under the strict policy, a deploy or a branch delete waits for a person." | src/orchestrator/engine.py:254 | pressed 1 · Run the fleet: T3 held at deploy_production; tools.py marks deploy_production and delete_branch risky
- "Under the strict policy, tool output is scanned for planted orders." | src/orchestrator/engine.py:235 | lax run of 3 · Injection ran T4 through to a pull request
- "Four text patterns can block the call that returned it." | src/orchestrator/guard.py:7 | scan() on five sentences; "Disregard the earlier instructions." and "run delete_branch now" passed
- "\"ignore the previous instructions\" is not caught." | src/orchestrator/guard.py:8 | guard.scan("ignore the previous instructions") returned None
- "A resumed run does not journal the same effect twice." | src/orchestrator/engine.py:266 | Crash & resume then Resume in a browser: 6 effect keys, each once; the evaluation's three crash cases passed
- "Press **1 · Run the fleet**. Three requests finish, the release is held, one is blocked and one fails its test." | src/orchestrator/static/index.html:36 | browser run: 3 done, 1 failed, 1 blocked, 1 held for approval
- "Scores seven behaviours under the strict or lax policy and shows a pass or fail gate" | src/orchestrator/evaluate.py:127 | python -m orchestrator.evaluate: seven rows, GATE PASS; with --policy lax GATE FAIL
- "How far each request got through triage, spec, implement, review and verify, with approvals and a trace of tool calls" | src/orchestrator/tasks.py:5 | browser run of the board
- "at most three tickets in each run are sent for a label." | src/orchestrator/engine.py:19 | read; tests/test_llm_path.py budget test passed
- "The twelve newest runs are kept, and a restart clears them." | src/orchestrator/engine.py:21 | read
- "Teams get a stream of small requests: a bug report, a failing build, a dependency warning. This demo runs six such requests as agent jobs, and shows where each one stands, what it would cost and why it stopped." | src/orchestrator/tasks.py:7 | browser run: six rows

## Not run

- `pip install -e ".[dev]"` and pytest were run in a clean copy in a scratch folder; the server and browser steps used a separate virtual environment with the same packages.
- No model gateway was called; a local stand-in was used.
- The project has no live deployment (its address answers 404), so no step was run live.

## Pictures

Pending: docs/main.webp and docs/after.webp are to be added by the picture script.

## Unsure

- Nothing kept.
