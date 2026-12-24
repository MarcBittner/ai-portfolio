# Release gate for therapy and clinical-trial transcript models

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://therapy-transcript-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A team that reads therapy sessions and trial check-ins with a model has to decide whether
a new version is safe to ship. This app scores the new version against the one in use, on
three questions: did the person express risk, did the clinician answer with empathy, and
was the reply safe. It then says ship, hold or blocked, and why.

**Live demo: [therapy-transcript-release-gate-demo.tanglement.dev](https://therapy-transcript-release-gate-demo.tanglement.dev)**

All transcripts, people and raters are invented.

![Release decision for a candidate model](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/therapy-transcript-release-gate/docs/decision.png)

## Try it

1. Open the page. **v2 speaker-aware** is already selected and reads **BLOCKED**: it scores worse than production.
2. In **Candidate**, pick **v3 label repair plus a second labelling round**. It reads **SHIP**, with the gain and its interval.
3. Pick **v4 the one with the great score**. Its accuracy is higher still, and it reads **BLOCKED** because benchmark transcripts are in its training file. Click a case number to read one.
4. Open **Segments and failures**, then click an example to see the transcript, the three votes and both answers.
5. Open **Try a transcript** and press **Score with candidate and production**.

## Screens

| Screen | What it does |
|---|---|
| Release decision | Verdict, accuracy per label, risk recall, cases fixed and broken, McNemar p, bootstrap interval, sample size, leakage count |
| Segments and failures | Scores by setting, speaker count, speaker-label quality and risk wording, plus grouped mistakes |
| Offline vs production | Benchmark score, the same score re-weighted to the live mix, and a labelled live sample |
| Expert labels | Fleiss kappa for three raters and a queue of split votes |
| Try a transcript | Probabilities for one exchange you type |

## How the AI is kept honest

- **A candidate is compared on the same transcripts as production.** The interval resamples transcripts, so it says little about wordings the benchmark does not contain.
- **A gain has to clear zero to ship.** An interval that includes zero reads HOLD, so a small real gain can wait for more data.
- **Training overlap blocks the release.** The check matches words with speaker names removed. A paraphrased copy passes it.
- **A drop in risk recall blocks the release.** It applies to segments with at least 25 risk transcripts and a fall above 5 points. Smaller groups are shown but do not block.
- **Indirect wording is where raters disagree.** The queue lists those cases first, because a single label there is weak evidence.

![Scores by segment and failure modes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/therapy-transcript-release-gate/docs/segments.png)

## Architecture

```mermaid
flowchart LR
  D[Invented transcripts<br/>three rater votes] --> T[Train scikit-learn models]
  T --> S[Score benchmark and live sample]
  S --> C[Bootstrap, McNemar,<br/>segments, leakage]
  C --> G[Ship, hold or blocked]
  G --> W[FastAPI page]
  G --> CI[Command line exit code]
```

## Stack

| Part | Choice |
|---|---|
| Models | TF-IDF features and logistic regression in scikit-learn |
| Statistics | NumPy bootstrap, SciPy exact binomial test |
| Service | FastAPI and one static page |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m releasegate.gate v3      # exit 0 only on SHIP
uvicorn releasegate.api:app --port 8080
```

## Technical details

- Data: `data.py` builds 1,500 training, 600 benchmark, 400 live-sample and 800 second-round transcripts from written phrase lists with fixed seeds. No transcript repeats between splits. The first training set sees part of each list, so the benchmark holds wordings it was not trained on. The second round sees more of each list, not all of it.
- Raters: the three votes are simulated by flipping the intended label, more often on indirect wording. They show the arithmetic, not how real clinicians behave.
- Speaker setups include a third person in the room and swapped speaker labels, a common diarization error. There is no audio.
- Label repair in v3 is a small classifier that decides from the words whether a turn is clinician, client or other.
- Shift: the population stability index compares speaker-label quality and risk wording between benchmark and live mix.
- Privacy: typed text is scored in memory and not stored.
- Not included: real clinical data, a neural model, or a finding about any real product. These models are too simple for real risk detection.
