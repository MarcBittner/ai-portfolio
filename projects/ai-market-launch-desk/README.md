# AI market launch desk

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A prediction market is only as good as its rules. This desk ranks what people who follow AI are
arguing about, checks a draft question and its resolution rules for wording traders could dispute,
runs the awkward cases against the rules, and only then plans the launch.

**Live demo: [ai-market-launch-desk.demo.tanglement.ai](https://ai-market-launch-desk.demo.tanglement.ai)**

The labs, models, benchmarks, mention counts, prices and trader numbers are all made up. Nothing is
listed, posted or bought.

## Try it

1. Press **Guided tour**, or go on by hand.
2. With the benchmark question picked, read the findings and the UNDECIDED cases.
3. Press **Fill in a suggested rule set**. The findings clear and a launch plan appears.
4. Change the tie rule, and watch the answer to the tie case change.
5. Pick the AGI question and see what a word nobody can check does.
6. Move the budget and the ranking weights.

## How it decides

| Part | Rule |
|---|---|
| Ranking | Talk volume, weekly growth, a source that can decide it, and how soon it resolves; markets already listed go last |
| Wording check | A list of words that invite argument, one yes-or-no question, a source, a dated and zoned cutoff, every kind-specific choice made |
| Awkward cases | Each case is answered by the choice that covers it, or shows UNDECIDED |
| Channel plan | Free channels, then the paid set with the most expected traders inside the budget |

**Limits.** The wording check is a word list and a few patterns; it does not judge meaning, so a
person still reads every rule. The rate card is invented, not measured.

## Run it

```bash
pip install -e '.[dev]'
pytest
uvicorn marketdesk.api:app --port 8080
```
