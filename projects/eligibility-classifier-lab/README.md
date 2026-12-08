# eligibility-classifier-lab

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-API%20%2B%20SPA-009688.svg) ![Tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)

**Live:** https://eligibility-classifier-lab.demo.tanglement.ai

An experiment bench for a regulated classification problem: does a product qualify for pretax health spending (HSA/FSA)? Each product gets one of three answers: **ELIGIBLE**, **LMN** (qualifies with a letter of medical necessity) or **INELIGIBLE**. A wrong "eligible" is a compliance problem, a wrong "ineligible" loses a sale, so the bench scores the two errors separately.

![The lab after running the candidate](docs/screenshot.png)

The page is the loop an applied-ML engineer actually runs: state a hypothesis, run it against labelled data, read the errors, turn each error into the next experiment, and let a gate decide whether the change ships.

## Try it (about three minutes)

1. Open the live link. The production classifier has already run on 80 labelled products: **83.8%** accurate, but it approves **8 of 27** products the standard excludes. The gate says so.
2. Pick **retrieval-v2** and press **Run eval**. Accuracy rises, no ineligible product is approved, every slice holds, and the gate passes.
3. Under **Failed cases** click one. You see the product, the human label, the candidate's answer, the rule it cited, and a plain-language judge rationale.
4. Under **Failure clusters** the failures are grouped by cause (for example "negated modifier": a sugar-free vitamin gummy). **Turn into regression cases** pins them; the next run includes them.
5. Pick **retrieval-v2-wide** and run it. It scores *higher* than production overall (about 87%), and the gate still **blocks** it and names the failing slices (sleep, environment): it approves 6 products the standard excludes.
6. **Calibrate the LLM labeller** sends 8 products to the shared model gateway. Agreement with the human labels is measured against a 75% threshold, and the page shows which model tier answered. Right now the small CPU fallback model agrees on about half, so it is shown as **not trusted as a judge**, which is the honest result.

From a terminal: `python -m eligibility_lab eval --candidate retrieval-v2-wide` prints the gate and exits 1.

## Why it is built this way

- **Experiments are switches you can read.** Each candidate is one configuration of the same pipeline (retrieval, cues, exclusion pass, negation handling), so a result can be attributed to a change instead of a new system.
- **The ground truth is itself measured.** Two simulated annotators label every product; the adjudicated label is the gold, and Cohen's kappa between them (0.91) is a gate. A model cannot be "better" on labels nobody trusts.
- **The gate encodes the cost of errors.** Overall accuracy is not enough: a candidate may not lose more than two points in any slice, and may not approve more than one ineligible product per slice or 10% overall.
- **The model proposes, code decides.** The LLM is shown the three nearest rules and picks one; code turns that into a label and discards any reply that is not exactly one offered rule id.
- **Failures become tests.** A pinned failure persists in the run registry and is scored on every later run.
- **Labelled honestly.** Data is synthetic and fictional; the standard is invented for the demo and is not legal or tax advice. The small deterministic classifiers are stand-ins: the bench is the point, and they are tuned on a set this small, so the numbers show the method, not a production accuracy.

## Run it locally

```bash
cd projects/eligibility-classifier-lab
pip install -e ".[dev]"
uvicorn eligibility_lab.api:app --port 8080     # http://127.0.0.1:8080
python -m eligibility_lab eval --candidate retrieval-v2
pytest -q
```

Set `LLM_GATEWAY_URL` to a gateway that serves `POST /v1/chat/completions` to enable the live model panels. Without it the deterministic bench still runs and the model panels say "unconfigured".

## Technical details

- **Stack:** Python 3.11, FastAPI, pydantic, SQLite (stdlib), one static page with no build step. No external service is required for the bench itself.
- **Data (`data.py`):** 80 products, 4 slices of 20 (nutrition, fitness, sleep, environment). 27 INELIGIBLE, 45 LMN, 8 ELIGIBLE. Each case has two annotator labels and an adjudicated gold with a gold rule id; four cases are annotator disagreements.
- **Rulebook (`rulebook.py`):** 12 numbered rules, each with a label, text and cue terms.
- **Candidates (`classifiers.py`):** `retrieval-v1` (TF-IDF cosine of the product against rule text, top rule's label), `retrieval-v2` (adds rule cues, an exclusion pass for non-goods, unsupported claims, mixed bundles and medical-grade textiles, and negation handling such as "sugar-free"), `retrieval-v2-wide` (cue pass without the exclusion pass, first rule in rulebook order wins). The four switches can be edited in the UI to run a variant.
- **Metrics (`metrics.py`, `evaluate.py`):** accuracy, per-class precision/recall/F1, macro-F1, confusion matrix, per-slice accuracy, rule-citation accuracy, false-eligible count and rate, Cohen's kappa. All pure Python and reproducible to the digit; `reports/baseline-retrieval-v2.json` is the stored report and a test requires the run to reproduce it exactly.
- **Gate:** label kappa >= 0.80; overall accuracy not below production; no slice more than 2 points below production; at most 1 ineligible approval per slice and 10% overall. The `regression` slice is reported but not gated. `python -m eligibility_lab eval` exits 1 when the gate blocks.
- **Judge and clusters:** a deterministic judge classifies each miss as compliance risk, lost sale or wrong tier and cites expected and cited rules. Clusters group misses by confusion pair and cause (negated modifier, bundle, vocabulary gap, cue conflict), each with a next-experiment suggestion.
- **LLM path (`llmclf.py`):** OpenAI-compatible `POST /v1/chat/completions` on the shared gateway, `temperature 0`, 6 tokens. Visitor id is forwarded. Replies are accepted only if they contain exactly one of the offered rule ids. Calibration runs the fixed 8-case set in a background thread and reports agreement, tiers used and pass/fail against the 75% threshold. Offline-tier answers are never counted as labels. Per-visitor limit of 30 model calls per 10 minutes.
- **State:** run registry and pinned regression cases in SQLite at `DB_PATH` (default `/tmp/eligibility_lab.db`); no other writes, so the container runs with a read-only root filesystem.
- **Deploy:** `Dockerfile` (non-root, `$PORT`), `GET /health`, 256 MB / 0.5 CPU (`oracle.conf`); deployed with `scripts/deploy-oracle.sh eligibility-classifier-lab`.
- **Tests (`tests/`):** metrics known values, dataset shape, classifier cases, stored-report reproduction, gate pass and block with named slices, judge, clusters, CLI exit codes, API (run, overrides, pinned case persistence and idempotence, validation), and the LLM client against a stubbed gateway (tiers, discarded replies, calibration pass/fail/offline).
