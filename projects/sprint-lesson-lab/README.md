# sprint-lesson-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://sprint-lesson-lab-demo.tanglement.dev

![outdated lesson code shown next to the current version](docs/screenshot.png)

An instructor of an AI engineering course has to keep lessons current, teach live code and spot which student team is in trouble before the final presentation. This lab does those three jobs. The lessons, answer key and teams are invented.

## Try it
1. On **1. Adapt the sprint**, press **Sprint 4: retrieval-augmented generation**. Outdated code is shown beside the current form, and the demo steps to re-run are marked.
2. On **2. Live lecture**, press **4. Measure it: hit rate and MRR**. Reranking raises the score from 0.907 to 0.944, and the two questions still missed are listed.
3. On **3. Guide the teams**, press **Team Birch: recipe-planning agent**. It is not ready: its judge score fell and its README has no try-it path.
4. Press **Team Cedar** (not ready) and **Team Atlas** (ready) to compare.
5. Back on the first tab press **Explain with model**. A short note appears, labelled with what wrote it.

## Why it is built this way
- Written rules decide what is outdated and which team is ready. A model only phrases the result.
- Each lecture cell shows its own source, so students read the code that produced the numbers.
- A team whose score dropped is not ready, however good its latest number looks.

## Technical details
- Python 3.11, FastAPI, one static page. Retrieval (BM25, rerank, scoring) uses the standard library.
- `drift.py` holds the outdated-code rules, `teams.py` the readiness rules.
- The reranker is a word-matching stand-in for a trained model.
- `LLM_GATEWAY_URL` enables the model note; a note with a number not in the facts is rejected.
- Tests (pytest) cover the code rewrites, ranking scores, team verdicts and note rejection.
- Not included: real course files, repository scanning, sign-in.

```sh
cd projects/sprint-lesson-lab && docker build -t sprint-lesson-lab . && docker run -p 8080:8080 sprint-lesson-lab
```
