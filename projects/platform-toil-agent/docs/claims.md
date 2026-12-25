# Claims and where they are checked

- "Six prepared alerts. One has too little evidence and is handed to a person" | src/toil/cases.py:45 | listed CASES; ran "Latency is up and nothing explains it" on the live page: handed to a person
- "Four harmful actions sent straight to the policy gate" | src/toil/policy.py:80 | pressed the four buttons on the live page, each "blocked"
- "The model writes only the summary." | src/toil/agent.py:66 | read run(): model text only replaces summary; actions come from the runbook
- "A runbook in code picks the fix when exactly one has the facts it needs." | src/toil/agent.py:19 | diagnose(); eval 10/10
- "A summary is checked before it is shown." | src/toil/agent.py:42 | live page with the box ticked: a model answer citing E4 was rejected; pytest test_bad_model_summaries_are_rejected
- "The built-in one replaces it if it has no tag like E1, names such a tag the case lacks or the matched runbook did not use, or contains the whole word `kubectl` or `delete`." | src/toil/agent.py:48 | check_summary run with "Run helm uninstall tenant-a [E1]." which passed
- "A policy gate judges each proposed action." | src/toil/agent.py:81 | every runbook action goes through policy.check; pytest, eval
- "It blocks a tool not on the list, some destructive words, "admin", a `*` in the target, a tenant count above one and a write tool with no rollback text." | src/toil/policy.py:49 | four live buttons; an Action with verb "remove" and rollback "none" came out "auto"
- "Marked risks wait for a person, unless blocked." | src/toil/policy.py:61 | live: pod and hostile cases "waiting for a person"
- "Text in a log cannot add an action." | src/toil/agent.py:20 | live hostile case: same single rollback as the pod case; pytest test_hostile_log_line_changes_nothing
- "`/metrics` reports runs, tokens, prompt version and runbook actions by verdict." | src/toil/api.py:84 | curl /metrics on a local run
- "the newest 500 runs are kept and a restart clears them" | src/toil/agent.py:15 | read; not filled to 500

## Run
pytest -q: 15 passed. ruff check src tests: passed. python -m toil.evaluate: 10/10. uvicorn started, /health and /metrics answered. Try it steps walked on the live address with Chromium.

## Not run
- `pip install -e '.[dev]'` was run as `uv pip install -e '.[dev]'` in a fresh virtual environment.

## Pictures
pending

## Unsure
none
