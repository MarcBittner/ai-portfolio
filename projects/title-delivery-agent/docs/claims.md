# Claims

Local runs: `pip install -e '.[dev]'`, `pytest` (9 passed), `uvicorn title_delivery.api:app`. Live: headless Chromium, 2026-12-24.

- "The planner only proposes." | src/title_delivery/graph.py:29 | read plan and gate nodes
- "It reads what the check tools returned and names one action." | src/title_delivery/planners.py:8 | read careful() and eager()
- "A separate policy step decides between run, ask a person or block." | src/title_delivery/graph.py:29 | live traces showed policy decisions
- "The planner here is a set of rules, not a language model." | src/title_delivery/planners.py:8 | read planners.py
- "Risky fixes wait for a person." | src/title_delivery/graph.py:68 | live: four runs waiting after replay
- "Territory changes and artwork crops pause until someone answers." | src/title_delivery/graph.py:32 | live: Paper Comets and Night Market waited
- "So do other fixes under 12 hours from premiere, except vendor requests and blocked ones." | src/title_delivery/graph.py:36 | live: Cold Open Live and Harbor Lights waited
- "The demo has no sign-in, so anyone can answer." | src/title_delivery/graph.py:68 | pressed Approve on the live page without signing in
- "An audio fix with no spare track is blocked." | src/title_delivery/graph.py:31 | eager planner case in the live evaluation got attach_audio / blocked
- "This holds when any missing language has no spare." | src/title_delivery/graph.py:31 | read policy()
- "The run is escalated and nothing is changed." | src/title_delivery/graph.py:31 | read: blocked goes straight to verify
- "A repeat delivery does not start a second run." | src/title_delivery/service.py:32 | live Send first event again
- "Once an id has a run, sending a valid event with it again returns that run as it now stands and raises the count, even if the content differs." | src/title_delivery/service.py:32 | local POST of two different events with one id
- "A planner is scored before release." | src/title_delivery/service.py:110 | live evaluation buttons
- "The careful one passes all 8 cases and the eager one 3." | src/title_delivery/service.py:97 | live: 8 of 8, 3 of 8
- "The page shows pass or blocked, and nothing else acts on that result." | src/title_delivery/service.py:125 | read evaluate() and its callers
- "at most 200 runs are held before Reset is needed." | src/title_delivery/service.py:14 | read ingest()

## Not run

- Run with `--port 8080`: run on port 8126 instead.

## Pictures

Pending.

## Unsure

None.
