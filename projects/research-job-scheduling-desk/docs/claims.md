# Claims, for the reviewer

- "A GPU or hour count from the model is matched against numbers in your words." | src/gpuq/intake.py:66 | parse_model: 8 GPUs with no number stated returns None (tests/test_core.py); 12 GPUs and 16 hours swapped is accepted
- "A number also counts times 8 when the text contains \"node\", and times 24 when it contains \"day\", even inside \"today\"." | src/gpuq/intake.py:28 | parse_model accepted 16 for "2 nodes" and 24 for "1 day"; the pattern is a substring test
- "The model decides only a log that no rule recognises, and it can call such a log healthy." | src/gpuq/api.py:141 | stub model replying healthy for "GPU 6 missing from lspci after reboot" gave category healthy
- "The healthy rule matches the word \"ok\", so it can be wrong too." | src/gpuq/nodes.py:30 | log "all fans ok but GPU missing" was classed healthy
- "A direct API call can still make any allowed state change without approval, and no validation test is run." | src/gpuq/api.py:157 | POST /api/move draining, validating, in_service on gpu-01 all answered 200
- "A log that gives orders is not sent to the model." | src/gpuq/api.py:136 | live app, triage of gpu-02: "not sent to a model", nothing proposed; other wording does not match the pattern in nodes.py
- "Repair cannot jump straight to in service." | src/gpuq/nodes.py:13 | live app, Try: return to service now on gpu-07 after Approve: refused
- "The leadership update is checked for digits not in the facts, and for the first project's name." | src/gpuq/llm.py:85 | tests/test_api.py with an invented number; a stub reply "Ship backfill scheduler and fire the research team." was shown as written
- "Five projects, each simulated alone and ranked by recovered money per engineer-week" | src/gpuq/sim.py:233 | live Roadmap tab listed five rows in that order

## Not run

None of the Try it steps. All were done on the live address with a browser.
The four commands were run on a copy of the folder with Python 3.13: 13 tests passed, the eval gate passed, `/health` answered.
The check ran with --no-net: github.com pages answer 403 from this session.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing kept that was not tried.
