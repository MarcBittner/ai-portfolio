# campaign-answer-judge

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://campaign-answer-judge-demo.tanglement.dev

![judge agreement screen for the candidate writer model](docs/screenshot.png)

A campaign research team wants AI answers about which message moves which voters. Another model, the judge, grades those answers. This demo asks the question that comes first: does the judge agree with people, and does it still agree after the writing model changes? When it does not, the page says so, takes new labels and retrains. All data is invented, including the raters.

## Try it

1. Open the page. **Writer model** is *Model A (in production)* and the green box says the judge can be used.
2. Set **Writer model** to *Model B (candidate)*. The box turns red: the judge now disagrees with the raters on all three rubric lines.
3. Press **Add 80 labelled Model B answers and retrain**. The box turns green again.
4. Press **Check answers**. Each card shows the answer, its source, the judge's score and the rater votes. Change a label and press **Save my label and retrain**.
5. Press **Optimize context**, then **Search 24 context settings**. The share of held-out answers that the raters pass rises sharply from the starting settings to the chosen ones.

## Why it is built this way

- Agreement is Cohen's kappa with a bootstrap range, shown next to rater-against-rater kappa. Plain accuracy looks good even for a judge that passes everything.
- Test questions are never trained on. A label you save moves that answer out of the test set.
- The context search picks settings on one group of questions and reports them on another, with the raters' result beside the judge's. A search that only reads the judge would reward the judge's mistakes.
- The judge is small and trains in about a second, so relabelling and retraining happen while you watch.

## Technical details

- Python 3.11, PyTorch (CPU), FastAPI (`/docs`), SQL over an in-memory SQLite table of message-test results. The page is plain HTML and JavaScript.
- Judge: a one-hidden-layer network with a linear shortcut, three outputs, over source-grounding checks and hashed answer words. Each output is temperature-scaled on a separate calibration split. Temperature scaling does not always lower the calibration error, and the page shows both numbers.
- Sources are retrieved by TF-IDF cosine similarity.
- The two writer "models" are rules with typical language-model slips (wrong figure, wrong audience, overclaiming, rounding), seeded by hashing, so every run is the same. No language model is called.
- Your labels stay in your browser tab and are sent with each request. Nothing is stored on the server.
- Tests: pytest for retrieval, the agreement story (passes on A, fails on B, recovers with labels), the held-out rule, the search and the API.
- Not included: real raters, an LLM-as-judge baseline, fine-tuning a language model, sign-in.

```sh
docker build -t campaign-answer-judge . && docker run -p 8080:8080 campaign-answer-judge
```
