# Claims

- "The gate reads a floor, not an average." | src/leeway/gate.py:17 | live weight-loss page shows floor 0.942; pytest
- "A short run of right answers does not pass: under 30 later cases with facts, the verdict is not enough data." | src/leeway/gate.py:95 | read judge; local build gives not enough data for most kinds
- "Rules are tested on cases held back." | src/leeway/adapter.py:93 | read learn step; local leeway build
- "The agent tool never says deny." | src/leeway/mcp_server.py:11 | live Take away: knee kind approve, weight-loss route_to_person
- "A kind marked no AI needed can be approved without answering questions, so the tool trusts the kind it is given." | src/leeway/gate.py:150 | live call with no answers returned approve
- "The hindsight leak is measured." | src/leeway/leak.py:1 | live How we checked: facts kept 0.826, request line 0.731
- "That shortcut is right 92.1% of the time, and the gate still blocks it because its floor is 0.896, under the 0.90 target." | src/leeway/gate.py:106 | live button press
- "It takes the lower end of a 95% interval on later cases." | src/leeway/gate.py:7 | z = 1.959964
- "A spot check by the build agent agreed on 45 of 50, not by a clinician." | data/dmhc/agreement.json:1 | live How we checked page
- "Limits on live calls: 60 a day in all and 10 an hour per visitor." | src/leeway/llm.py:14 | read
- "Needs Python 3.11 or later, Node with npm, `curl` and a connection to download the public data and an embedding model." | pyproject.toml:8 | built here with Python 3.12 and Node 20

## Not run

- `leeway serve` could not bind port 8080 here (taken); the same app was started with uvicorn on another port.
- `ANTHROPIC_API_KEY` locally: no key; the live answer was seen on the live address.
- pytest: 61 passed, 1 failed here (tests/test_unreachable.py, a network timing case).

## Pictures

pending
