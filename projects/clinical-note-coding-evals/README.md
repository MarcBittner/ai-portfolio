# clinical-note-coding-evals

Turns dental visit notes into procedure codes, each tied to the sentence that supports it, and decides whether a new prompt version is allowed into production. A version is promoted only if it passes a regression gate scored per code against expert labels, so a change that looks fine on one blended score but breaks one code is stopped and the failing slice is named.

**Live:** https://clinical-note-coding-evals.demo.tanglement.ai (78 synthetic notes in four slices, no real patients).

## Try this (about 3 minutes)

1. **Run eval on production.** Prompt version v2 is scored on all notes: per-slice and per-code precision, recall and F1, the share of expected revenue captured, and the fees billed for work the note does not support (the compliance risk).
2. **Open a failed case.** A note where the extractor billed a crown that was only recommended. The expert label, the extractor's code and the evidence judge's reason sit side by side.
3. **Show failure clusters.** Errors are grouped by cause (recommended work billed as done, wrong surface count, wrong tooth count). Each has a suggested prompt fix and an **Add as test case** button that creates a new labelled note, which joins every later run.
4. **Try to promote v4.** v4 is tuned for recall and its overall F1 is within half a point of production, but the gate blocks it: bitewing precision and prophylaxis recall fall, in the diagnostic and preventive-perio slices. **Promote v3** passes and becomes production.
5. **Ask a live model.** The shared gateway runs the selected prompt on the note. The page says which model answered; the reply is checked by code (known codes, real sentence numbers, no impossible code pairs) and graded against the experts. A small model often gets it wrong, and the page shows that rather than hiding it.

The same gate runs from the command line and exits 1 when it blocks: `python -m codingevals.cli gate v4`.

## Why it is built this way

- **Prompts are reviewed like code.** The four prompt versions are files in `src/codingevals/prompts/`; production moves only through the gate.
- **Per code, not one score.** A blended F1 hides a regression in one code. The gate checks every code with at least three examples, every slice, a floor per slice, and that billed-but-unsupported fees do not rise.
- **Rules reject impossible combinations.** An evaluation of two types, or a cleaning billed with root planing, is held for review instead of billed.
- **The judge is measured too.** The evidence judge is checked against 41 expert-labelled sentences (92.7% agreement); below 90% agreement or kappa 0.7 the gate refuses to run on it.
- **Offline first.** Scores reproduce exactly without a model; the live model is an extra.

## Run locally

```bash
cd projects/clinical-note-coding-evals
./run.sh setup
./run.sh serve          # http://127.0.0.1:8043
./run.sh test
./run.sh eval gate v4   # exit 1: blocked
```

## Technical details

- Python 3.11, FastAPI, pydantic; static page, no build step; SQLite (`DATA_DIR`, default `/tmp`) holds production pointer, run history and added cases. Container serves `$PORT`, `GET /health`.
- `data.py`: 19 scenario templates generate 78 notes with expert labels (code and supporting sentence), including declined work, planned work, history mentions and abbreviated surfaces. `catalog.py`: 17 codes with fictional fees and the exclusivity rules.
- `extract.py`: v1 to v4 as rule extractors that stand in for the prompt versions offline; each flag mirrors one instruction in the prompt text. `validate` holds exclusive combinations.
- `judge.py`: coarse evidence judge (procedure family present, not declined, planned or historical). It cannot see wrong-variant errors; the page says so. Calibration: `EXPERT_EVIDENCE` in `data.py` includes cases the judge gets wrong.
- `metrics.py`, `gate.py`, `clusters.py`: per-code and per-slice scores, revenue and exposure, confusions, gate checks, cause clusters.
- `live.py`: numbered note and code list sent to the shared gateway (`LLM_GATEWAY_URL`, 60 max tokens); reply parsed as JSON, then by pattern, then validated. The tier label is shown; offline is never presented as a model.
- `eval/stored-report.json` is the stored result; `python -m codingevals.cli report --check` and the tests compare a fresh run to it.
- Limits: the notes come from templates written alongside the rules, so numbers guard the pipeline and are not a benchmark of a model; v3 still misses abbreviated surfaces and a crown preparation visit, shown rather than hidden. Fees are fictional.
