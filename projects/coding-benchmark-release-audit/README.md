# Coding benchmark release audit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coding-benchmark-release-audit-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A coding benchmark gives AI agents programming tasks and ranks them by how many they solve. The
ranking is wrong when the benchmark is wrong: a hidden test fails correct work, a test lets wrong
work pass, or the agent could look up the answer. This demo is for the person who signs off such a
ranking. It finds the tasks that cannot be trusted, lets you repair them and shows how the ranking changes.

**Live demo: [coding-benchmark-release-audit-demo.tanglement.dev](https://coding-benchmark-release-audit-demo.tanglement.dev)**

The agents, tasks and runs are invented. The verdicts are not: the server runs the tests on the patches.

![The first run: four of six tasks have a finding](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-benchmark-release-audit/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Marten leads with 79% and the heading starts with **Do not publish**. Press **Publish release**: it is refused, and the four tasks that block it are named.
2. In **Read durations with more than one unit**, a hidden test demands an error message the issue does not mention. Press **Drop test_rejects_garbage**. It is not applied, because a patch known to be wrong would then pass.
3. Press **Loosen test_rejects_garbage**. 12 stored patches are graded again and 6 verdicts change. Heron rises from 67% to 83%.
4. Open **Remove repeated tags** and press **Loosen test_each_tag_once**. Open **Split a row that has quoted cells** and press **Add test_doubled_quotes**: Marten's four passes turn into failures. Open **Compare version numbers** and press **Seal the repository history**: its 12 runs become void.
5. Press **Publish release**. Heron is now first with 95% and Marten has 70%. The release must still call it a tie: Heron does better on only 2 of the 5 scored tasks.

## What it does

- **Who fixes more issues?** Scores as first run and after repairs, with the finding and runs of each task.
- **What the release may claim** says whether the gap between the two best agents proves a lead.
- **Repair the task** offers repairs and says what each one does to the stored runs.
- **Grader check** shows the tests run on patches known to be right or wrong.
- **What the agents submitted** shows each patch, the test line it failed and the commands of the run.

## Why it is built this way

- **Defects are found by running code.** Each task has two correct patches and at least two wrong ones, one of them the original code. The tests must accept the correct ones, reject the wrong ones and say the same in five repeats. The limit: a defect that these patches do not touch stays hidden.
- **Changing a test is not the same as changing the task.** After a test change the stored patches are graded again. After a change to the issue or the repository they are not, because the agents worked with the old one. Those runs are void. The limit: this demo does not run agents, so the task stays out of the score.
- **The task is the unit of evidence, not the run.** The claim uses an exact paired sign-flip test over tasks. The limit: with fewer than 6 tasks this test cannot prove a lead, however large the gap is.
- **A model may give an opinion, and code checks its quote.** If the quoted words are not in the line it names, the answer is dropped and a plain text rule is used. The limit: a real quote can still be misread, so the opinion does not touch a score.

![After the repairs and the release: Heron leads, one task is held for new runs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coding-benchmark-release-audit/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Tasks, tests and stored patches] --> G[Grader: a new process per patch]
  G --> F[Findings per task]
  F -->|open finding| R[Repair]
  R -->|test changed| G
  R -->|issue or repository changed| H[Runs void, task held]
  F -->|no open finding| P[Release notes]
  H --> P
  C[Paired test over tasks] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python with FastAPI |
| Page | One HTML page with plain JavaScript, no build step |
| Model | An OpenAI-compatible address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest, over the audit rules, the reader and the HTTP API |

## Run it

Needs Docker.

```bash
docker build -t coding-benchmark-release-audit .
docker run -p 8080:8080 coding-benchmark-release-audit   # http://localhost:8080
```

Or with Python 3.11 or newer, tests included:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m releaseaudit
```

## Technical details

- **Grading:** a patch gets a new Python process and 5 seconds. The hash seed changes between repeats to expose tests that depend on set order. The same patch, tests and seed give the same verdict, so a result is reused until the server stops.
- **Model:** `LLM_MODEL` names a model if the address needs one. The app sends no key. It passes the visitor's IP address on as `x-visitor-id`. The screen says which one answered.
- **State:** visitors share the repairs. They live in memory and a restart clears them.
- **Not included:** running agents, writing your own test or patch, and sign-in. The tasks are single small functions. The agents' command logs are written by hand. A separate process is not a sandbox for hostile code.
