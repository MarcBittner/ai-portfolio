# Claims

- "Submitted settings are validated." | src/agent_factory/spec.py:44 | read the field limits and tool validator; ./run.sh test, 112 passed, 8 skipped
- "A record with an unknown tool name, or a step budget outside 1 to 12, is rejected." | src/agent_factory/spec.py:44 | read the model
- "Tools come from the allowlist." | src/agent_factory/planner.py:30 | read planner, llm_planner and native
- "The input check is a short list of patterns." | src/agent_factory/agent.py:20 | pressed Try a prompt injection on the live page: blocked, 0 steps
- "Output redaction matches fixed formats." | src/agent_factory/guardrails.py:28 | read the patterns
- "A local model path skips both checks." | src/agent_factory/static/index.html:673 | read run() and the browser loop
- "Ready-made settings for general helpers and pipeline roles" | src/agent_factory/spec.py:80 | live page lists both groups
- "The tests use it and generated projects get their own version. The web app's `/run` does not." | src/agent_factory/api.py:164 | POST /run with hitl true on the live address returned status complete
- "It is part of the settings record, but runs on this page do not pause for it." | src/agent_factory/api.py:164 | same POST

## Not run
- steps 1 and 2 were run on the live page; step 3 through POST /run and step 4 through POST /scaffold/zip on the live address

## Pictures
- pending, added by the picture program
