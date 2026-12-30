# District process primitives

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Five school districts run the same extra-hours pay request five different ways. This bench merges
them into shared steps with per-district settings, then replays requests through both to show
whether anyone's pay, status or required signature changes.

**Live demo: [district-process-primitives.demo.tanglement.ai](https://district-process-primitives.demo.tanglement.ai)**

The districts, rules, rates and requests are made up. No AI model is called.

## Try it

1. Press **Guided tour**, or go on by hand.
2. Press **Drop the cruft and replay**: fewer steps, nobody affected.
3. Untick **Office manager looks it over**: it cites no rule, yet repeat requests now get paid.
4. Untick a rate step: that district's staff stop being paid.
5. Under **Which prototypes graduate**, move the bar and watch the verdicts.

## How it decides

| Part | Rule |
|---|---|
| Required | The step cites a law, a board policy or a bargaining agreement |
| Unwritten rule | No citation, but removing it changes an outcome: ask the district before dropping it |
| Cruft candidate | No citation and no outcome changes across the replayed requests |
| Template | The same step in every district is shared; differing numbers become settings |
| Graduation | Weekly use, paying districts and upkeep against a bar set in advance |

**Limits.** A replay proves nothing about a case that is not among the requests. The steps were
mapped to shared kinds by hand; this bench does not read real forms.

## Run it

```bash
pip install -e '.[dev]'
pytest
uvicorn procbench.api:app --port 8080
```
