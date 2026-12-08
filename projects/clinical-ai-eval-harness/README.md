# clinical-ai-eval-harness

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

![The gate blocking a regressed candidate](docs/screenshot.png)

An evaluation harness for the hard case: scoring an AI system on patient records when the right answer is not settled, and when the grader itself can be wrong.

It scores four candidate triage systems on 80 invented patient records (visit notes, scan descriptions, phone-call transcripts, and records that mix all three). Each record has a panel of three doctors, and in some of them the doctors disagree. The harness then does what a careful evaluation team would do:

- strips anything that tells the model it is being tested or what the answer is,
- checks the grader against human verdicts before it is allowed to score, and prints its error rate next to every score,
- clusters the failures, turns a cluster into permanent test cases, and
- blocks a change when a slice of the data gets worse, naming the slice.

**Live:** https://clinical-ai-eval-harness.demo.tanglement.ai

All data is synthetic. There is no real patient information anywhere in this project.

## Try this (about 3 minutes)

1. Press **Run eval** on the baseline. Read the score per slice and the grader error rate.
2. Pick **v3-audio-light** and run it. It drops the call transcripts to save time. The gate blocks it and names `audio` and `multimodal`.
3. Open a failed case. The record, the doctor panel, the candidate's answer and the grader's reason sit side by side.
4. Pick **v4-key-reader**, untick **De-cue records** and run. It looks as good as the baseline and passes the gate, but only because three in four records carry a leaked answer key. Tick the box again and it is blocked.
5. Under **Failure clusters**, press **Add as test case**. The cases are stored, stripped of cues, and join every later run as a `regression` slice. After this, a candidate that leans on leaks is caught there too.

The **Grader audit** panel shows where the grader disagrees with the humans. Choosing the `naive-judge` grader shows the other half of the rule: a grader below the agreement threshold is refused, and no run is recorded.

## Why it is built this way

- **Panel credit, not one right answer.** A prediction scores the share of the three doctors who agree with it. Contested cases are marked and can never be a clean pass or fail.
- **The grader is audited first.** 30 human-labelled rationales measure how often the grader is wrong. The report carries that error rate with a confidence interval. Below 85% agreement or kappa 0.70 the run is refused.
- **Leaks are removed before scoring.** The leak audit counts the records that carry an answer key; de-cuing strips them. The leaky candidate shows what happens when you skip it.
- **Reproducible and tamper-evident.** Every run is stored with the dataset hash and a hash chained to the previous run. **Re-run** recomputes the report from scratch and compares it.
- **Honest model label.** Candidates and the scored grader are deterministic and need no model. The optional **Ask a model to judge this case** button calls the shared LLM gateway and shows which tier answered. If a small fallback model or the offline tier answered, the page says so.

## Run it

```bash
pip install -e ".[dev]"
uvicorn clinical_eval.api:app --port 8080        # http://127.0.0.1:8080
clinical-eval                                      # baseline: exit 0
clinical-eval --candidate v3-audio-light           # exit 1, "BLOCKED on audio, multimodal"
clinical-eval --candidate v4-key-reader --keep-cues  # exit 0: the inflated score
pytest
```

## Technical details

- Python 3.11, FastAPI, pure-Python scoring, SQLite for the run registry (in memory by default, a file under `DATA_DIR` when set), one static page. One container, `$PORT`, `GET /health`.
- `data.py`: 80 records, 20 per slice (`note`, `scan`, `audio`, `multimodal`), three-doctor panels, 8 contested. Three in four records start with an answer-key header.
- `candidates.py`: `v1-keyword`, `v2-negation-aware` (baseline), `v3-audio-light` (drops one modality), `v4-key-reader` (reads the leaked key). Rule-based, so latency is measured and token cost is zero.
- `graders.py`: `rubric-judge` accepts a rationale when every cited phrase is present, un-negated and implies the label. It misses paraphrases and does not notice red flags a rationale leaves out; the audit set contains four such cases (2 false supports, 2 false rejects), which is why its measured error rate is 13%, not 0. `naive-judge` accepts everything and fails calibration.
- `evaluate.py`: panel credit per case, per-slice mean, confusion matrix, failure modes (`negation_missed`, `ignored_modality`, `vocabulary_gap`, `false_alarm`, `contested`, `other`). Gate: a core slice under 0.70, or any slice more than 0.05 below the baseline run, blocks. The `regression` slice is compared with the baseline only.
- `registry.py`: `hash = sha256(prev_hash + config + dataset_hash + report)`; timing telemetry is outside the hash. `GET /api/runs/{id}/verify` re-runs and compares, `GET /api/runs` checks the whole chain.
- `llm.py`: optional `POST {LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id, returning `x_tier` and `x_label` untouched. Without `LLM_GATEWAY_URL` the tier is reported as `offline`.
- API: `GET /api/dataset`, `GET /api/cases/{id}`, `GET /api/audit?judge=`, `POST /api/run`, `GET /api/runs`, `GET /api/runs/{id}`, `GET /api/runs/{id}/verify`, `POST /api/clusters/add`, `POST /api/judge/live`.
- Limits: the doctor panels and audit verdicts are authored for the demo; the candidates are rule-based stand-ins for model systems; image and audio are represented by text descriptors, not pixels or waveforms.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
