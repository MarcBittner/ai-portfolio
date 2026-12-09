# hermetic-build-replay-checker

A checker for the question "can this build be replayed exactly?" It takes a recorded build (every action's pinned inputs, toolchain digest and output digest), replays it from those pins on a fresh worker, and reports any action whose output is not byte-identical, with the cause named and the fix stated. It also catches a cache that serves a stale artifact and a cache entry torn by a worker that died mid-write.

The build is a small toy: five actions (three object files for a theorem-prover kernel and its big-number glue, a link step, a proof replay). Each action's output is a pure function of what it reads, so a defect shows up as a real hash difference, not a canned message.

## What to try (about three minutes)

1. Press **Hermetic build**. Recorded on worker A, replayed on worker B (different clock, build directory and file-listing order): every action replays to the same digest.
2. Press **Timestamp baked into an object**. `kernel.o` differs, and the two actions after it are marked *downstream* (they differ only because an input did). The cause is found by rebuilding that action under a changed clock, build directory and listing order, one at a time: the dimension that flips the hash is the cause.
3. Try **Build directory baked into an object** and **Link order follows the directory listing**. Same probe, different dimension.
4. **Replay worker has a different compiler**: the replay is refused before any hash is compared, because the worker's toolchain digest is not the recorded one.
5. **Cache key leaves out a header**: a cache hit for `kernel.o` is rejected because its stored input digests no longer match the pinned inputs.
6. **Worker died mid-write**: a half-written cache entry for the linked binary fails its digest check, is discarded, and the action is rebuilt. The replay still ends identical: the failure cost a rebuild, not the run.
7. **Explain** words a result with a language model. Code then checks that every action and cause the answer names exists in the report; tick "simulate a wrong model answer" to watch a made-up action get rejected and the template text shown. **Run all scenarios** scores the checker on all seven planted cases.

## Why it is built this way

- **Hashes decide, the model only explains.** Whether an output differs, and why, is computed. A wrong action or cause in the model's text sends the page back to the template.
- **Causes are found by experiment, not guessed from names.** A mismatch with unchanged inputs is rebuilt with one variable perturbed at a time.
- **Never serve what you cannot verify.** A cache entry is used only if its input digests match the pinned inputs and its content matches its recorded digest.
- **Honest about the model.** The page labels the tier that answered, or says the template text was used and why.

## Run it

```
docker build -t hermetic-build-replay-checker .
docker run -p 8080:8080 -e PORT=8080 hermetic-build-replay-checker
# optional model: -e LLM_GATEWAY_URL=https://<gateway>
```

Without Docker: `pip install -e ".[dev]"`, then `uvicorn replaycheck.api:app` and `pytest -q`.

## Technical details

- Python 3.11, FastAPI, one static page, no database, no state. Non-root container on `$PORT`, health at `GET /health`.
- `core.py` holds the action graph, the recorder, the replayer and the perturbation probe; `explain.py` the model call and its check; the shared gateway client is `llm.py`.
- The toolchains, sources and workers are synthetic; no real compiler is run.
