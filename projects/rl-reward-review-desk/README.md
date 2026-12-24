# RL Reward Review Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rl-reward-review-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Model: OpenAI API](https://img.shields.io/badge/model-OpenAI_API-555)

AI agents learn by practising tasks, and a small program called a grader pays them a reward for good work.
When the grader is wrong, the agent learns the wrong thing. This desk helps a reviewer find the wrong rewards,
repair the grader, and decide whether the task can be listed.

**Live demo: [rl-reward-review-desk-demo.tanglement.dev](https://rl-reward-review-desk-demo.tanglement.dev)**

All tasks, agents and records are invented.

![The review of a refund task, on hold because the grader ranks the wrong agent first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rl-reward-review-desk/docs/screenshot.png)

## Try it

1. Open **Returns desk, partial refund**. It is on **Hold**: the grader ranks Agent B first, the evidence says Agent A is better. Under **Did these runs do the task?**, press **Yes, should be paid**. **Really solved** for Agent A settles at 75%.
2. Under "customer_told refuses correct work", press **Suggest a fix**. The built-in rules tried to remove the check first. Refused: `run-10` never told the customer and would be paid. The accepted change asks for one message with the amount. Press **Apply fix**.
3. Do the same for **Wrong work earns full reward** (two runs refunded twice) and **Doing nothing is paid**. Now it is **Ready to list**.
4. Press **Approve for listing** to get the record.
5. Press **Remove customer_told** to break it again. Three holes open. **Undo** brings the check back.

## What it does

| Part | What it does |
|---|---|
| Hold or Ready to list | The decision, and what the grader paid next to what was really solved |
| What blocks this task | Each problem with its evidence, and a ruling or a suggested fix |
| Runs and probes | Runs in rows, checks in columns. Click a run for its tool calls and its end state next to the reference |
| Grader checks | Edit checks or the prompt, then **Score the stored runs again** |
| Decide | A listing record with the solve rate and the changed checks, or a note that sends the task back to its creator |
| Open your own | Paste or choose a YAML file |

**Contractor access cleanup** passes at once. **Stock transfer between sites** wants a code that the prompt omits. After a ruling and the fix, all six runs solve it, so it stays on hold as too easy.

## How the AI is kept honest

- **Stored runs decide, not the model.** A model may write a change to a check. The app scores the runs and probes again and refuses the change if it pays new wrong work or refuses new correct work. Mistakes that no run or probe makes stay unseen.
- **It works without a model.** Rules try to remove, loosen or rewrite the check under the same test. The screen says who wrote the change.
- **Probes look for holes before an agent does.** The app replays the reference solution with one step skipped, done twice, or given one wrong value. Extra harm on top of a finished task shows only in recorded runs.
- **A person rules where evidence ends.** If only wording differs, or a check wants something the prompt does not mention, the run waits for a ruling. Suggested changes respect it. A manual edit that breaks it raises a new problem.
- **Old runs are not reused by mistake.** A new check can score old runs. A new prompt cannot, so changing it marks them stale. A downloaded file opened again starts fresh.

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
| Model | Optional. An OpenAI-compatible address in `LLM_GATEWAY_URL` that asks for no key, called with httpx |
| Tests | pytest and Vitest |

## Run it

Needs Docker.

```bash
docker build -t rl-reward-review-desk .
docker run -p 8080:8080 rl-reward-review-desk   # http://localhost:8080
```

To connect a model, set `LLM_GATEWAY_URL` in the container.

## Technical details

- **Privacy:** the server stores nothing. The work stays in the visitor's browser until **Reset sample data**. A connected model receives the prompt, seed data, checks, up to three example runs and the visitor's network address.
- **Safety:** submitted SQL runs behind a SQLite authorizer. Checks may only read. Random functions and the usual ways to read the clock are refused.
- **Limits:** 200 KB per task, 60 runs, 20 checks, 80 probes, 1000 rows. Tools must be SQL on SQLite.
- **Not proven:** a refused run that ends differently from the reference counts as a failure unless the reviewer rules otherwise. A loosened check looks for the amount, not the meaning. The downloaded YAML carries the checks, not the rulings.
- **Tests:** rewards for the first two samples were worked out by hand. Others cover hostile SQL and bad model answers.
- **Not included:** sign-in, running agents, sending the note.
