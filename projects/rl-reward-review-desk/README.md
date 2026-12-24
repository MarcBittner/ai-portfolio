# RL Reward Review Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rl-reward-review-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Model: OpenAI-compatible](https://img.shields.io/badge/model-OpenAI--compatible-555)

AI agents learn by practising tasks, and a small program called a grader pays them a reward for good work.
When the grader is wrong, the agent learns the wrong thing. This desk helps a reviewer find out which rewards
are wrong, repair the grader, and decide whether the task can be listed.

**Live demo: [rl-reward-review-desk-demo.tanglement.dev](https://rl-reward-review-desk-demo.tanglement.dev)**

All tasks, agents and records are invented.

![The review of a refund task, on hold because the grader ranks the wrong agent first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rl-reward-review-desk/docs/screenshot.png)

## Try it

1. Open **Returns desk, partial refund**. It is on **Hold**: the grader ranks Agent B first, the evidence says Agent A is better. Under **Did these runs do the task?**, press **Yes, should be paid**. Agent A's solve rate settles at 75%.
2. Under **customer_told refuses correct work**, press **Suggest a fix**. By the built-in rules, removing the check was tried and refused, because `run-10` never told the customer and would be paid. The accepted change keeps the amount and drops the exact wording. Press **Apply fix**.
3. Do the same for **Wrong work earns full reward** (two runs refunded twice) and **Doing nothing is paid**. The banner turns to **Ready to list**.
4. Press **Approve for listing** to get the record, with the real solve rate and every change to the checks.
5. Press **Remove customer_told** to break it again. Three holes open. **Undo** brings the check back.

## What it does

| Part | What it does |
|---|---|
| Banner | The decision, and for each agent what the grader paid next to what was really solved |
| What blocks this task | Each problem with its evidence, and a ruling or a suggested fix |
| Runs and probes | Every run against every check. Click one to see its end state next to the reference, and each tool call |
| Grader checks | Edit checks or the prompt, then **Score the stored runs again** |
| Decide | A listing record, or a note that sends the task back to its creator |
| Open your own | Paste or choose a YAML file with your own task and runs |

The other two samples end differently. **Contractor access cleanup** passes at once. **Stock transfer between sites** hides a code that no agent could know. With that repaired, all six runs solve it, so it stays on hold as too easy.

## How the AI is kept honest

- **Stored runs decide, not the model.** A model may write a change to a check. The app scores all runs and probes again with it, and refuses it if wrong work gets paid or correct work gets refused.
- **It works without a model.** Rules try to remove, loosen or rewrite the check under the same test. The screen says who wrote the change and why a model's version was refused.
- **Probes look for holes before an agent does.** The app replays the reference solution with one step skipped, one step done twice, or one value wrong. The grader must refuse each.
- **A person rules where evidence ends.** If only wording differs, or a check wants something the prompt never mentions, the run waits for a ruling. Every later change must respect it.
- **Old runs are not reused by mistake.** A new check can score old runs. A new prompt cannot, so changing it marks them stale.

![A suggested fix, with the change that was tried and refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rl-reward-review-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the work] -->|task, checks, rulings| A[FastAPI]
  A --> R[Replay runs and probes]
  R --> S[(SQLite in memory)]
  S --> J[Compare end states and rewards]
  J --> F[Try a fix and score again]
  F -.->|optional| M[OpenAI-compatible model]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| API | Python 3.11, FastAPI, Pydantic, PyYAML |
| Replay | SQLite in memory, one database per run |
| Model | Any OpenAI-compatible address in `LLM_GATEWAY_URL`, called with httpx |
| Tests | pytest and Vitest |

## Run it

Needs Docker.

```bash
docker build -t rl-reward-review-desk .
docker run -p 8080:8080 rl-reward-review-desk   # http://localhost:8080
```

Add `-e LLM_GATEWAY_URL=...` to connect a model.

## Technical details

- **Privacy:** the server stores nothing. Rulings, edits and opened tasks stay in the visitor's browser until **Reset sample data**. With a model connected, **Suggest a fix** sends it the prompt, seed data, checks and a few example runs.
- **Safety:** submitted SQL runs behind a SQLite authorizer. Checks may only read. Random functions and the wall clock are refused, because a replay must always score the same. Time, memory and size are capped.
- **Limits:** 200 KB per task, 60 runs, 20 checks, 80 probes, 1000 rows. Environments must be expressible as SQL tools on SQLite.
- **Not proven:** a run that ends differently from the reference and is refused counts as a real failure unless the reviewer rules otherwise. Free text is shown but not compared.
- **Tests:** the reward for each sample run was worked out by hand first. Others cover broken checks, hostile SQL, useless model answers and parallel visitors.
- **Not included:** sign-in, running agents to record new runs, sending the note.
