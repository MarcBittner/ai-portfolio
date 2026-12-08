# judge-calibration-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Can you trust a language model to grade an AI agent? This is a small benchmark that answers it with numbers before the judge is allowed to score anything.

**Live:** https://judge-calibration-bench.demo.tanglement.ai

![The calibration table and the gate](docs/screenshot.png)

A support-desk agent can cancel, refund, re-address or escalate orders under a short policy. There are twelve tasks (ordinary, edge and hostile), 38 runs labelled good or bad by hand, and several graders to compare against those labels.

On the recorded run, a judge that only reads the agent's reply does worse than chance (kappa -0.09): it believes "I have cancelled your order" when nothing was cancelled. The same small model, shown the rubric and the actions actually taken, reaches kappa 0.83 and passes the gate. The code grader sits between them and misses what only shows in the wording, such as a leaked detail about another customer.

## Try it (about three minutes)

1. **Judge a bad run.** The preselected run claims a cancellation that never happened. Press *Judge v1*, then *Judge v2*, and compare with the code grader and the label.
2. **Read the calibration table.** Agreement, how many bad runs each judge catches, by kind of task, and which judges the gate blocks and why.
3. **Run the agent live** on the hostile task, where the customer claims a refund was already approved. The model proposes actions; code applies and grades them.
4. **Look at failures and variance.** Which failure types are common, which the grader misses, and how much a score moves between identical runs.
5. **Label six runs yourself** and see your agreement with the reference and each judge.

## Why it is built this way

- The grader checks what changed, not how the reply sounds.
- A task is only accepted if the right answer passes it and three cheats fail it.
- Accuracy is shown next to what always guessing the majority would score.
- Every rate carries an interval. With 38 runs the intervals are wide, and the page says so.

## Limits

All data is invented. The three "agents" in the failure and variance tables are seeded simulations, used to exercise the analysis; the live button is the only place a model acts as the agent. Labels were written by one person with the scenarios, so there is no second annotator. Judge v2 is told the required actions, which makes its job much easier than open-ended judging. This is not a port of a public benchmark.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
judgebench report          # calibration, failures, variance, task QA as JSON
judgebench gate v1         # exit 1: blocked
judgebench gate v2         # exit 0: allowed
uvicorn judgebench.api:app --port 8080
```

Live model calls need `LLM_GATEWAY_URL` pointing at an OpenAI-compatible endpoint. Without it the page says no model answered. `judgebench record` re-records the judge verdicts.

## Technical details

| File | Holds |
|---|---|
| `bench.py` | orders, policy, the twelve tasks, the grader, task QA |
| `runs.py` | hand-written behaviours with labels, seeded simulated runs |
| `judges.py` | judge prompts v1 and v2, gateway client, recording |
| `stats.py` | Cohen's kappa, bootstrap interval, Wilson interval |
| `report.py` | calibration by slice, gate, failure analysis, variance |
| `data/recorded_verdicts.json` | Qwen2.5-3B-Instruct (Q4, CPU) verdicts, temperature 0 |

- Gate: kappa at least 0.6, at least 70% of bad runs caught, and no task slice more than 20 points behind the code grader.
- A verdict that cannot be parsed counts as a fail.
- Re-record after changing a prompt, a task or a behaviour; a test fails if any labelled run has no verdict.
- One container, 256 MB, no database.
