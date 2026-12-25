# Claims in the README of multitenant-stream-platform

- "A job is stopped at event 230 and restored from its last checkpoint. The results match a run with no crash, and 30 events are replayed." | src/stream_platform/engine.py:71 | local copy, headless browser, 2026-12-24: YES, replayed 30
- "Now 80 events are replayed, and the results still match." | src/stream_platform/engine.py:49 | engine.recovery_demo(7,230,150): identical True, replayed 80
- "A crash does not change the answer." | src/stream_platform/engine.py:49 | tests/test_platform.py and the Recovery tab with checkpoint 50 and 200
- "A quota keeps a burst local." | src/stream_platform/engine.py:94 | local copy, headless browser, 2026-12-24: with quotas only ml-features paged; without, all three
- "An error blocks the apply." | src/stream_platform/iac.py:41 | local copy, headless browser, 2026-12-24: sample blocked; iac.plan("nonsense") returned apply True
- "Fixed rules give the Flink verdict." | src/stream_platform/fit.py:14 | local copy, headless browser, 2026-12-24: use-flink and do-not-use-flink for the two tick sets

## Not run

- Step 4 with the edited manifest was run through iac.plan, not typed into the page.
- Step 2 was run through the engine, not the page (the page was run at 200).
- No live address answers: 404 on five host names.
- ./run.sh ran on a copy, with the virtualenv made by uv because this machine lacks the venv module.

## Pictures

pending: a script adds docs/main.webp and docs/after.webp later

## Unsure

none
