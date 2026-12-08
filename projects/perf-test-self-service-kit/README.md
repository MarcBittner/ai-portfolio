# perf-test-self-service-kit

Performance testing that a service team can run on its own. Describe a service in plain English and get a working k6 load test and a CI job. Feed in a run and get a verdict that compares it with the service's own history, plus a short evidence note to paste into the merge request.

**Live:** https://perf-test-self-service-kit.demo.tanglement.ai. All services and numbers are synthetic and fictional.

## Try this (about 3 minutes)

1. Press **1. Analyze a routine change**. Nothing moved: verdict PASS, with the p95 chart against the last 12 runs on the main branch.
2. Press **2. A regression the threshold misses**. A search service is 20-30% slower, still under its threshold. A threshold-only check says PASS; the baseline-aware check says FAIL and the note says so.
3. Press **3. Noisy baseline: should it fail?** The runner is noisy and the change is within the noise. The answer is "rerun three times", not a failure.
4. Press **4. Generate a k6 test from plain English**. The description becomes a profile, a k6 script and a merge-request CI job, followed by a 7-rule lint of the script (thresholds equal the objective, open load model, VU cap, every endpoint tagged). Then press **Try an incomplete description** and see it refuse and say what is missing.
5. Press **5. Show the eval**: five run classes, 20 generated runs each, per-class accuracy beside the threshold-only baseline, and the gate. The routine-change class misses 1 of 20.
6. **Ask the paved road** answers questions from eight short guidance sections and shows which section it used.

Tick the optional box to let a free hosted model word the notes and the guidance answers. The page names the model, and says so when its output was rejected.

## Why it is built this way

- **Code decides, the model words.** Verdicts come from tested statistics. A model only phrases the note, and its text is kept only if it names the service and adds no number the code did not produce.
- **A threshold alone is not evidence.** It catches a breach, not a quiet regression, and it fails on noise. Runs are compared with the median of recent runs using robust statistics.
- **The generator refuses.** A description without endpoints, a rate or an objective is not guessed at. It is read by a deterministic parser; a 3B CPU model needed over a minute for the same extraction, so the model is not in that path.
- **Self-service.** The output is a file a team owns: thresholds live in the test, the CI job runs only when the service source changes, and the summary is published as an artifact.
- **Works offline.** No key is needed; the model switch is optional.

## Run locally

```bash
cd projects/perf-test-self-service-kit
./run.sh setup
./run.sh serve     # http://127.0.0.1:8087
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database. State is regenerated from (scenario, seed). `GET /health`, serves on `$PORT`.
- `data.py`: five scenarios on three fictional services (routine change, quiet regression, error creep, noisy runner, saturation), each with 12 baseline runs, a candidate run and a stepped ramp.
- `analyze.py`: median and scaled MAD of baseline p95, relative change and robust z; verdict order is hard threshold breach, then significant regression (change at least 15% and z at least 3), then inconclusive (change at least 5%, z under 3), then warn, then headroom (knee of the ramp, headroom under 1.25x target), then pass.
- `scriptgen.py`: regex parser (`METHOD /path (weight%)`, rps, duration, p95, error rate), validator with bounds, k6 script (constant-arrival-rate, thresholds, tagged endpoints, `handleSummary`), GitLab CI job, 7-rule lint.
- `guidance.py`: BM25 over eight sections. `evaluate.py`: per-class accuracy, generator lint, retrieval check; gate at 90% per class.
- `llm.py`: shared gateway client; tiers labelled in the UI (`offline`, `fallback` small CPU model, free hosted model).
- Honest limits: the data is synthetic, the noisy class is scored "no fail" (pass or inconclusive both count), and the k6 script is linted, not executed against a live service here.
