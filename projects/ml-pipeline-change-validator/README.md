# ml-pipeline-change-validator

The plumbing behind a clinical-risk model, small enough to read: a three-step pipeline (prepare data, train, evaluate) whose outputs are cached and versioned, a run that survives a killed worker, and a gate that says whether a library, data or config change kept model quality intact.

## What it shows

- **Reproducible, versioned steps.** Each step's artifact is named by a hash of its inputs and upstream hash. Change the training setting and only training and evaluation re-run.
- **Failure recovery.** Kill the worker mid-training, press re-run, and the earlier steps are reused instead of repeated.
- **A change gate for model quality.** A candidate is compared with the baseline on AUC, accuracy and calibration, for all patients and for those under and over 55, plus a check that the patient mix did not shift.
- **A checked review note.** A model words the review; code rejects the wording if it uses a number that is not in the comparison or contradicts the verdict.

## Try it (about 3 minutes)

1. The baseline loads: three steps ran, with their hashes.
2. Press **Library upgrade: float32 maths**. Only training and evaluation re-run; the gate says ACCEPT.
3. Press **Preprocessing change: missing lab value becomes 0**. The gate says REJECT, with the numbers.
4. Press **Preprocessing change: drop rows**. Overall numbers look fine but the over-55 share of patients collapses; the gate rejects it.
5. Press **Config change: learning rate 300**: training diverges and the run reports it.
6. Press **Worker killed during training**, then **Re-run (resume)**: preparation shows as cached.
7. Press **Draft the review note with the model** and read the label under it.

## Technical details

- Python 3.11, FastAPI, one static page. Training is a real logistic regression in plain Python on a seeded synthetic cohort (700 patients, older patients miss the lab value more often); it runs in well under a second.
- `pipeline.py`: step hashing (`sha256` of step, relevant config, upstream hash), in-memory cache, injected failure, float32 emulation, AUC by pairwise ranking, divergence check. `gate.py`: limits (AUC 0.01, accuracy 0.02, Brier 0.01, subgroup accuracy 0.03, cohort share 5 points). `llm.py`: shared gateway client and the note checks.
- If the gateway is missing, busy or offline, the page shows the code-written note and says so.
- Endpoints: `GET /health`, `GET /api/scenarios`, `POST /api/run`.
- Tests: `pytest -q`; lint: `ruff check src tests`. Container listens on `$PORT`.
- Not covered: GPUs, real frameworks, distributed scheduling, or a persistent artifact store (the cache is in memory and resets on restart).
