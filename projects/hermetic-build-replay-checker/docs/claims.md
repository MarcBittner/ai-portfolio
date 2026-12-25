# Claims

Local runs: a copy of the project, `pip install -e ".[dev]"` (Python 3.13), `uvicorn replaycheck.api:app --port 8105`, Chromium driven by Playwright. The same clicks were run on the live address.

- "The model words the result but does not decide it." | src/replaycheck/explain.py:36 | read core.replay (no model call); Explain with the model on the live address changed only the Explain box's text
- "Status and cause come from comparisons in `core.py`." | src/replaycheck/core.py:176 | pressed each scenario button locally with no gateway; statuses and causes appeared
- "A cause is found by experiment." | src/replaycheck/core.py:127 | timestamp, build directory and link order scenarios gave clock, build_dir, listing
- "When a step with no cause yet differs although the built files it reads match the recording, it is rebuilt with the clock, build directory or listing order changed, one at a time." | src/replaycheck/core.py:234 | same three scenarios; downstream steps showed no cause
- "A half-written cache entry is not used." | src/replaycheck/core.py:213 | Worker died mid-write: prover rejected, replayed digest equal to recorded
- "A stale entry is flagged, but its bytes still go to the link step." | src/replaycheck/core.py:223 | Cache key leaves out a header: kernel.o stale, prover and proof.cert downstream
- "The model's text gets a narrow name check." | src/replaycheck/explain.py:23 | called check(): libfoo.o and stale_cache rejected; lib-kernel.o, a real step blamed wrongly, "a stale cache" and Libfoo.O passed
- "the build has five steps: three object files, one link and one proof replay." | src/replaycheck/core.py:35 | replay tables
- "Some odd replies, such as empty (null) content, make the request fail." | src/replaycheck/explain.py:47 | replaced llm.chat with a reply whose text is None: TypeError
- "with no gateway set, or a refused connection, the template text is shown." | src/replaycheck/llm.py:22 | no gateway set: "model unavailable (no gateway configured)"; unreachable case read at src/replaycheck/llm.py:52, not run
- "Run all scenarios" | src/replaycheck/static/index.html:35 | button pressed locally and live: a row for each of the seven scenarios

## Not run

- `docker build` and the container: no Docker daemon here.
- `LLM_GATEWAY_URL` locally: no gateway here. A model answer was seen on the live address only.
- `uvicorn` on its default port 8000: run on port 8105.

## Pictures

Pending. `main.webp`: the timestamp scenario. `after.webp`: the stale cache scenario.

## Unsure

- None.
