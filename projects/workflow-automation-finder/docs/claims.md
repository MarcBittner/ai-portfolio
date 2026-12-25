# Claims

- "A step qualifies when a webhook, a message one system sends another, carries its input, and at least 85% of cases end the same way." | src/waf/mining.py:27 | Analyze for each customer (local and live): one step per customer marked automate; the others have no event. MIN_DETERMINISM is 0.85 at mining.py:7
- "A wrong log gives a wrong ranking." | src/waf/mining.py:21 | read: the share is counted from the log's outcome field
- "Code checks each saved signature and compares mapped fields with expected records." | src/waf/integration.py:158 | probe: build and replay; Generate gave 10 of 10 for Northbound Freight, 6 of 10 for Ridgeback Support; status set at view.py:28
- "It tests the mapping, not the handler code, which keeps the old mapping after a diagnosis." | src/waf/view.py:31 | Diagnose failures, then Artefact tab: handler CONFIG has no fallback; a captured message to that handler returned 422
- "A tool-choosing model could validate a different mapping." | src/waf/tools.py:65 | read: validate_integration takes the config as an argument and view.py:28 does not compare it with the built one. Not run with a model
- "The diagnosis tries one change for the most common failure, a new field rule or an extra signature header, then replays the saved messages." | src/waf/integration.py:194 | Diagnose failures on Ridgeback Support: one fallback added, all pass; read for the signature branch
- "When it has no change to try, it replays the old mapping." | src/waf/integration.py:199 | second reader: read and probe
- "If two mapped fields are renamed, one run does not repair them." | src/waf/integration.py:199 | probe: renamed two Northbound fields and re-signed; diagnose returned fixed False
- "Number words, the symbol ½, or a right number used wrongly get through." | src/waf/narrate.py:16 | probe: "forty hours", "½ hour" and "did not pay off, 43% more hours" were kept
- "If a tool-choosing model calls no tools, its answer is shown without this check." | src/waf/agent.py:119 | second reader: stub model answer with 9999 was shown
- "A rule-based planner chooses the tools and the summary comes from a template." | src/waf/llm.py:205 | run.sh demo, and the local app with no keys and no gateway: route offline, all stages ran
- "4. Press **Diagnose failures**." | src/waf/integration.py:185 | live and local
- "The **Validation** tab shows 4 of 10 saved messages failing because a field moved, then a patch that passes." | src/waf/data.py:225 | Diagnose failures on Ridgeback Support, live and local: 4 of 10 fail, field_renamed, patch re-validated
- "**Data:** handwritten customers, with logs and saved messages from fixed seeds." | src/waf/data.py:223 | read: random.Random seeded by customer id; customers are literals at data.py:27
- "Each customer has eight weeks of log, with go-live in week five, and ten saved messages: six documented examples and four marked as captured from production." | src/waf/data.py:226 | read, and Validation tab shows six documented and four captured
- "**Limits:** an agent run makes at most eight tool calls." | src/waf/agent.py:22 | read: budget check at agent.py:96
- "The web app refuses a declared body over 64 KB and a POST with no declared length." | src/waf/api.py:54 | probe: a 70000 byte POST to /run returned 413
- "Risk search finds notes with precision 1.0 and recall 0.91." | src/waf/evalrun.py:96 | run.sh eval printed precision 1.0, recall 0.91
- "**Eval:** the top pick is right for the three customers, where \"most hours\" is right for none." | src/waf/evalrun.py:61 | run.sh eval and the Eval tab: ours 100%, most hours 0%

## Not run

- Docker build and run: not run; the README prints no Docker command.
- A real model choosing tools (Ollama, Anthropic, OpenRouter): no keys here.
- Python 3.11 itself: the tests ran on Python 3.13.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
