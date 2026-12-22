# agent-regression-attribution

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agent-regression-attribution-demo.tanglement.dev

![complaint, experiment result, cause table and graded tasks](docs/screenshot.png)

A team says "the agent got worse" and nobody can say why: the model, the prompt, a tool, the harness or a busy system. This demo turns the complaint into an experiment, runs the old and new setup on the same graded tasks, and then undoes one change at a time to show which one did it. The vaults, complaints and models are invented.

## Try it

1. The first complaint, from **Quant research**, is already picked. Press **Run experiment**. The result reads **Regression**: the pass rate falls from 98% to 33% and every release failure is a wrong unit.
2. Press **Find the cause**. Changing the **Model** back recovers 100% of the drop. The **Vault tool** recovers 92% at about a sixth of the cost per task, which is the trade-off to weigh.
3. In **Graded tasks**, press **Show trace** on **util-1**. The tool returned basis points, the agent reported them as a percent, and the grader rejected it.
4. Pick the **Engineering** complaint, press **Run experiment**, then **Find the cause**. The busy environment is the largest cause. Press **Try fix: Harness: tool errors back to retry twice**. The pass rate rises from 52% to 88% but still reads **Regression**, because the smaller model is also in this release.

## Why it is built this way

- Both runs use the same tasks and the same random draws, so a difference comes from the change and not from luck. The verdict is an exact McNemar test on the runs that flipped.
- The cause is found by undoing one change at a time, not by asking a model to explain the failure.
- Every trial gets a fresh folder of files, and the grader reads the answer file, not the agent's own account of what it did.
- The models are seeded stand-ins with a set slip rate and unit habit. That keeps the demo free and repeatable. Paging, retries, the tool's units and rate limits are real code paths.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), one static page with plain JavaScript.
- `tasks.py` holds 12 graded tasks, `harness.py` the sandbox, tools, agent loop and grader, `experiment.py` the paired comparison and attribution.
- Tests (pytest, in CI) cover the three complaints, each cause, the unit and paging faults, the statistic and the API.
- Not included: real model calls, a security sandbox for untrusted code, saved experiment history. The test treats trials of the same task as independent, so read p-values as a guide.

```sh
docker build -t agent-regression-attribution . && docker run -p 8080:8080 agent-regression-attribution
```
