# llm-eval-architecture

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

The evaluation setup I would build first for a team shipping an LLM-backed clinical decision-support assistant: benchmark suites, a judge that has to prove itself, a runner that scales across candidate systems, and a gate that stops a release when a slice gets worse.

It scores three candidate systems on 80 invented cases in four suites:

- **Triage** (structured output): a short vignette in, an urgency level out.
- **Summarization**: a visit note in, a summary out, scored for missing facts and invented doses.
- **Guideline question answering** (retrieval): did it find the right guideline, and quote the right line.
- **Medication extraction** (schema): free text in, a list of drug, dose in mg and frequency out.

**Live:** https://llm-eval-architecture.demo.tanglement.ai

All data is synthetic. There is no real patient information anywhere in this project.

## Try this (about 3 minutes)

1. Press **Run eval** on `prod-baseline`. Each slice shows its pass rate with a 95% interval, and the header shows how often the judge agrees with clinician-style labels.
2. Pick `v2-retrieval-tuned` and run. Every slice improves and the gate passes.
3. Pick `v2-fast-path` and run. Its overall pass rate is higher than the baseline's, yet the gate **blocks** it and names `triage` and `summarization`. Four emergencies were sent to a lower level and five summaries state a dose or drug the note never mentioned.
4. Open a failed case. The input, the expected answer, the candidate's output and the judge's reason sit side by side.
5. Under **Failure clusters** press **Add as test case**, then run again. Those cases now score as a permanent `regression` slice.
6. Pick the `naive` judge and run: it is refused, because it does not agree with the clinician labels. **Run all candidates** scores the three systems in parallel. **Fresh draw** generates a new synthetic set from a new seed and the same conclusions hold.
7. In **Judge calibration**, press **Ask a live model to judge 4 hard items**. A real model answers through the shared gateway and the page says which tier it was.

## Why it is built this way

- **A blended score hides regressions.** The fast path scores higher overall and is still unsafe. The gate looks at each slice, uses a paired bootstrap against the baseline run, and has two hard rules: zero emergencies triaged lower, zero invented doses.
- **The judge is measured before it scores.** 30 summaries carry a clinician-style verdict. The rubric judge must agree on 80% and reach kappa 0.60 or no run is recorded. It is deliberately imperfect (it accepts a summary that drops an allergy, and rejects a correct dose written in grams), and the page shows those disagreements instead of hiding them.
- **Reproducible to the digit.** The candidates and the default judge are deterministic. Every run is stored with its settings and dataset; **Re-run** rebuilds the report and compares hashes.
- **Failures become tests.** A cluster of failures is one click away from a stored regression case.
- **Honest labels.** The candidates are rule-based stand-ins for model pipelines, so their latency and cost are a declared profile, marked as such. The live judge button calls the shared LLM gateway and shows the tier that answered; a small fallback model is labelled as one.

## Run it

```bash
pip install -e ".[dev]"
uvicorn evalarch.api:app --port 8080        # http://127.0.0.1:8080
evalarch                                     # baseline: exit 0
evalarch --candidate v2-fast-path            # exit 1, "BLOCKED on summarization, triage"
evalarch --judge naive                       # exit 2, judge refused
pytest
```

## Technical details

- Python 3.11, FastAPI, pure-Python scoring, SQLite for the run registry (in memory by default, `EVALARCH_DB` for a file), one static page. One container, `$PORT`, `GET /health`.
- `generate.py`: seeded generator. Triage (8 emergent, 6 urgent, 6 routine, wording tiers A and B, negated decoys), 20 visit notes, 20 questions over 10 guideline excerpts, 20 medication lists. The guideline excerpts are invented; the questions are fixed, the other three suites change with the seed. `calibration_set()` builds the 30 judged summaries (faithful, paraphrased, dose swapped, invented drug, allergy negated, allergy omitted, diagnosis only).
- `candidates.py`: `prod-baseline`, `v2-retrieval-tuned`, `v2-fast-path`. Keyword triage with negation handling, section or abstractive summarisers, BM25 retrieval with optional stemming and query expansion, a regex medication parser with unit and frequency normalisation.
- `judges.py`: `rubric` extracts drugs, diagnoses, allergens and dose or week quantities from note and summary; unsupported items or a negation absent from the note fail it, coverage under 0.60 fails it. `naive` measures word overlap only. Calibration reports agreement with a Wilson interval and Cohen's kappa.
- `harness.py`: a thread pool scores cases; per-slice pass rate with Wilson intervals; triage confusion matrix; failure modes clustered per slice. Gate: any slice under 50%, any slice at least 10 points below the baseline with a paired-bootstrap interval entirely below zero, or any safety count above zero blocks. A run is scored against a baseline recomputed on the same cases, so added regression cases are compared like for like.
- `registry.py`: each run stores the dataset snapshot and a hash of the deterministic part of the report; timing is excluded from the hash.
- `llm.py`: `POST {LLM_GATEWAY_URL}/v1/chat/completions` on four hard calibration items, with the visitor id; `x_tier` and `x_label` are passed through. Without `LLM_GATEWAY_URL` the tier is `offline` and nothing is claimed.
- API: `GET /api/meta`, `GET /api/calibration`, `POST /api/run`, `POST /api/run-all`, `GET /api/runs`, `GET /api/runs/{id}`, `GET /api/runs/{id}/verify`, `POST /api/clusters/add`, `POST /api/judge/live`.
- Limits: the candidates are stand-ins, not model calls; the clinician-style labels are authored for the demo; guideline text is invented and is not medical advice.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
