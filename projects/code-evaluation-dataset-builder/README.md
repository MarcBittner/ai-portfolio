# code-evaluation-dataset-builder

![code-evaluation-dataset-builder](docs/screenshot.png)

A tool for building datasets that evaluate code-writing models. You define a task (a prompt, a reference solution and tests), a model attempts it, the attempt is run in a sandbox and graded, and each failure is kept as a dataset record with a verified correction and a one-paragraph reason. A quality page shows whether the dataset is any good: which tasks separate strong attempts from weak ones, which failure patterns appear, and how many of the apparent passes come from weak checks.

**Live:** https://code-evaluation-dataset-builder.demo.tanglement.ai

## Try this (about three minutes)

The page opens with a graded sample and the benchmark already loaded.

1. Click **1. Grade a flawed attempt**. The attempt passes the two visible examples, so a naive grader would accept it, and fails a hidden edge case (intervals that only touch are not merged). The failing input, the reason and a diff to the corrected solution are shown.
2. Click **2. Catch the shortcut**. This attempt memorises the visible examples. The naive grader passes it; the hardened grader fails it on hidden inputs and flags the literals it found in the code.
3. Click **3. Ask the live model**. A real model, reached through a shared gateway, writes the function. Its code is run and graded exactly like the scripted ones. The label names the tier that answered (here a small model on CPU, so expect 10 to 60 seconds the first time). If no model answers, the page says so and shows nothing in its place.
4. Click **4. Open the benchmark**. Three scripted attempt profiles across nine tasks: naive pass rate against hardened pass rate, failure patterns, and how many small breakages of each reference solution the tests catch.
5. Click **5. Export failures**. Every failure becomes a JSON line, validated against the published schema; the first record is shown.

At the bottom you can author your own task: paste a function, its test cases, and an attempt. **Check task** tells you whether the reference passes its own tests and how many small breakages of it the tests catch.

## Why it is built this way

- **Code decides, the model narrates.** Verdicts, failing inputs, failure patterns and metrics come from tested code that runs the attempt. The model writes the attempt (step 3) and, for its own failures, a two-sentence reason; if it returns nothing usable the reason is filled from a template and labelled as such.
- **Two graders on purpose.** The naive grader checks only the visible examples, which is how many datasets are scored. The hardened grader adds hidden edge cases, seeded random inputs compared with the reference, a large-input timing case and a check for memorised examples. The gap between them is the measure of how much of a pass rate is real.
- **A correction is not trusted until it is graded.** Each record's corrected solution is run through the same hardened grader and stamped verified or not.
- **Test strength is measured.** Each reference solution is mutated (operators flipped, constants nudged, `max`/`min` swapped) and the tests must notice. Surviving breakages point to equivalent code or to a missing case.
- **Deterministic.** The same seed gives the same hidden inputs, the same verdicts and the same result digest, with no model involved.
- **Honest about what is scripted.** `model-a`, `model-b` and `model-c` are written attempts shaped like a strong model, a model with one realistic flaw, and a model that games the visible examples. They are not real models; step 3 is the only real model call.

## Run it

```
pip install -e ".[dev]"
pytest -q
uvicorn dataset_builder.api:app --port 8080     # set LLM_GATEWAY_URL to enable step 3
```

## Technical details

- **Stack:** Python 3.11, FastAPI, Pydantic, `jsonschema`, one static HTML page. No database; the benchmark is computed at start and cached per seed. Container: non-root, read-only root filesystem, 384 MB.
- **Sandbox:** every program is screened (`screen.py`): import allow-list (`math`, `itertools`, `collections`, `re`, `heapq`, `bisect`, `functools`, `string`, `json`, `typing`, `dataclasses`, `statistics`, `operator`, `decimal`, `fractions`, `__future__`), no dunder attributes, no `exec`/`eval`/`open`/`getattr`-style names, 6,000 characters at most. It then runs in a child `python -I` with an empty environment, a restricted builtins table, memory (192 MB) and CPU limits, a per-case alarm (2 s), a wall-clock kill (8 s) and at most 1 MB of output. Before the first submitted line runs, the child gives up every system call except ten that computing needs (seccomp), so the kernel refuses files, the network, new programs and other processes even when the code gets past the Python checks. Where that lock cannot be set, nothing runs: running submitted code needs Linux on x86-64 or arm64. The lock protects the server, not the score: submitted code can report a false result for its own run. When both grading slots are taken, the API answers 503 at once and the page tries again. Requests above 64 KB are answered with 413, and **Check task** stops trying breakages after about 15 s.
- **Tasks:** 9 tasks in 3 families (data pipeline, service logic, algorithms) in `tasks.py`. Each has a reference, visible examples, hand-written hidden edge cases, a seeded input generator and, for two tasks, a large-input case. Hidden expected values come from running the reference on the generated inputs.
- **Verdict patterns:** `pass`, `syntax_error`, `forbidden_construct`, `load_error`, `runtime_error`, `timeout`, `wrong_answer` (a visible example fails), `edge_case_miss` (visible passes, hidden fails), `hardcoded_outputs` (every visible example's inputs or outputs appear as literals in the code).
- **Record schema:** `GET /api/schema` (JSON Schema 2020-12, no additional properties). Export is refused if any record fails it. `GET /api/export.jsonl?scope=failures|all&seed=N`.
- **API:** `GET /health`, `GET /api/tasks`, `POST /api/attempt` (`profile` or `llm`), `GET /api/benchmark?seed=`, `POST /api/validate`, `POST /api/author/check`, `POST /api/author/grade`.
- **LLM:** shared gateway, `LLM_GATEWAY_URL`. Attempt prompt capped at 220 tokens; the reason at 60. A reply from the gateway's offline tier is not shown as a model answer. The nine attempt requests are listed in the gateway pre-warm file so the first visitor is served from its cache.
- **Limits:** Python only. The same structure (task, reference, tests, sandboxed run, graded record) extends to other languages by swapping the runner; none is wired here. Mutation counts include equivalent mutants.
- **Tests:** `pytest -q` (171 tests): sandbox containment and timeouts, escape attempts against the kernel lock (`python tests/escape_check.py` runs these alone), malformed and oversized answers, screen, grading of every task by every profile, no false positive on the strong profile, loophole caught in every family, schema, reproducibility, API contract, gateway client against a fake gateway. `python walk.py URL OUT_DIR` drives the guided path in a browser.
