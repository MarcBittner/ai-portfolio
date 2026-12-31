# Retrieval lift desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://retrieval-lift-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company rolls out a search assistant to its staff. Before anyone says it works, three things
need checking: does search find the right page, did people get more done, and is the new
ranking better. This app answers each one and writes the readout.

**Live demo: [retrieval-lift-desk.demo.tanglement.ai](https://retrieval-lift-desk.demo.tanglement.ai)**

The articles, people and logs are all made up.

## Try it

1. **Ask** `where is my pay slip`, then switch between keyword, vector and hybrid search.
2. **Score** the three methods on 48 questions with a known right article and 8 that no article answers.
3. **Usage:** raise "adopters were already speeding up". The placebo check fails and the effect is no longer claimed.
4. **A/B test:** lose 20% of the new group's logs and the decision is blocked. Lose 5% and it is not noticed.
5. **Readout:** a short summary built from the numbers on the other steps.

## Technical details

- **Keyword search:** BM25 over 24 articles.
- **Vector search:** word co-occurrence vectors built from each article and its chat note. A small stand-in for a learned embedding model.
- **Hybrid:** reciprocal rank fusion of the two.
- **Answers:** the top article, quoted and cited, when its similarity is at least 0.7. No language model is called. The threshold was set on the same questions that score it.
- **Offline score:** recall at 1 and 3, nDCG@10, right and wrong answers, declined questions, and a paired bootstrap interval for the gain over keyword search.
- **Productivity:** SQL over SQLite. Difference-in-differences between people who chose the assistant and people who did not, with a placebo test on the weeks before it was switched on. A passing placebo does not prove the groups would have moved together.
- **A/B test:** sample ratio mismatch check, plain and CUPED estimates, smallest detectable gain.
- **Not included:** real usage data, a language model, stored data and sign-in.

The test questions and chat notes were written so that everyday wording differs from the official
wording, so the scores show how the test works, not which method wins on real data.

## Run it

```bash
cd projects/retrieval-lift-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn liftdesk.api:app --port 8080
```
