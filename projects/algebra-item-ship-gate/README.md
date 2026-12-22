# algebra-item-ship-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://algebra-item-ship-gate-demo.tanglement.dev

![a set of algebra questions held back because many fail the checker](docs/screenshot.png)

A course team uses AI to write algebra practice questions in bulk. A wrong answer key or a repeated choice in front of a learner costs trust. This demo tests each version of the question writer against limits for quality, reliability, speed and cost, and says SHIP or HOLD. It then picks the next question from how a learner behaved on a phone. All learners and events are invented.

## Try it
1. Press **Benchmark v1-templates**. It says **HOLD**: the checker finds wrong answer keys and repeated choices and lists them.
2. Press **Benchmark v2-templates**. It says **SHIP**.
3. Press **Benchmark v2-model-wording**. A language model writes story problems; wording that drops or changes a number is rejected. The verdict depends on what the model does on that run, so read the table to see which limit failed.
4. Press **Struggling learner** and **Pick next item**, then **Confident learner** and **Pick next item**. The second learner gets a harder question.
5. Press **New screen slows learners**. The drift check raises an alarm and recommends a rollback.

## Why it is built this way
- The checker puts each answer back into the equation in exact fractions, so it does not trust the key it was given.
- The limits are fields you can edit. A release decision is then a written rule rather than an opinion.
- Rejected or unanswered model requests count against reliability, so a model cannot look good by failing quietly.
- The model that predicts a correct answer is compared with and without phone signals on data it did not train on, to show whether the signals are worth collecting.

## Technical details
- Python and FastAPI, one static page.
- `items.py` holds the question writers and the checker. `learner.py` holds a logistic regression, its accuracy score (AUC) and the drift measure (population stability index). `gate.py` runs the benchmarks. `wording.py` calls an OpenAI-style endpoint set by `LLM_GATEWAY_URL`; without it every model request falls back to the plain equation.
- Benchmark runs are reused for ten minutes. The token price behind the cost figure is an assumption.
- Tests (pytest) cover the checker, both verdicts, rejected wording, the learner model, the drift alarm and the API.
- Not included: real learner data, sign-in, a question bank that is saved.

```sh
docker build -t algebra-gate . && docker run -p 8080:8080 algebra-gate
```
