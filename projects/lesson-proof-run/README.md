# Lesson Proof Run

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lesson-proof-run-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Bun](https://img.shields.io/badge/Bun-000000?logo=bun&logoColor=white)](https://bun.sh/)

Software now writes a new maths lesson for each child, each day, and nobody reads it before the child does.
This app works out the numbers in a lesson again with code, has only the wrong lines rewritten, and puts a
proved lesson in front of each child before their start time.

**Live demo: [lesson-proof-run-demo.tanglement.dev](https://lesson-proof-run-demo.tanglement.dev)**

The 40 children, their lessons and the mistakes in them are invented and stored as files.

![The run is over: 10 of 40 lessons had a wrong line, each with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lesson-proof-run/docs/main.webp)

## Try it

1. Press **Prepare tomorrow’s lessons**. In about 20 seconds the rows fill in, and the box above them counts the lessons with a wrong line.
2. Open **Child 07**. The voice says forty-six and the screen says 6 × 8 = 48. You see the repair and the second proof.
3. Press **Start again**, then **Kill the worker** half way. A worker with a new process number carries on, and **Finished steps run twice** stays 0.
4. Press **Writer goes down**. After about 30 seconds the clock passes 6:30 and the lessons due at 7:00 change to **reserve lesson**.
5. Under **Check your own lesson**, press **Check this lesson** on the example, or paste a lesson. The text is not stored.

The **3-minute tour** walks the same path.

## What it does

| Part | What it does |
|---|---|
| List of lessons | One row per child: its state and the first line that was wrong |
| Lesson of one child | Each version of the text, its proof, and why the mistake matters |
| What this run did | Repeated steps, refused calls, calls per ready lesson and tokens, from the call ledger |
| Publish without proof | Sends three updates by hand and shows the refusals |
| Check your own lesson | Marks each line of a pasted lesson, JSON or plain text |
| How good is the checker? | Scores the rules on 280 labelled lines and lists the misses |

## Why it is built this way

- **Code checks the maths, not a second model.** Exact fractions give the same verdict each time and cost no call. Of 30 wrong lines kept aside until the rules were finished, 2 were passed.
- **A line the rules do not understand goes to a person.** It is marked "not checked", and that is not a pass. On the same 60 lines that was 17. The rules can also misread a line.
- **The database holds the publish rule.** A trigger refuses `published` without a passed proof for the hash of that text. It trusts the `proof` table, so only the checker should be allowed to write there.
- **The whole lesson is proved again after a repair.** One stored repair in the sample breaks another line. After two tries the child gets a reserve lesson.
- **A finished step is not paid for twice.** Its result is stored under a key made from its input. A call in flight when the worker dies is sent again: up to four per kill.

![Child 07: the wrong spoken line, the repair and the second proof](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lesson-proof-run/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> N[Next.js app]
  N --> D[(PostgreSQL: steps, ledger, proofs, lessons)]
  S[Supervisor] -->|starts again after a kill| W[Worker, four slots]
  W -->|takes the step due first| D
  W -->|core, theme, repair| R[Writer route, stored answers]
  W --> P[Parser and rules on exact fractions]
  N --> P
  T[Trigger.dev tasks, not deployed] -.-> P
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 16, React 19, Tailwind CSS |
| Data | PostgreSQL, plain SQL migrations in the Supabase layout, row level security |
| Runs | Bun worker on `FOR UPDATE SKIP LOCKED` with leases; Trigger.dev tasks call the same steps |
| Tests | Bun test with fast-check, on a real PostgreSQL |

## Run it

Needs Bun, Node 22 and an empty PostgreSQL database with a superuser.

```bash
export DATABASE_URL=postgres://postgres:postgres@localhost:5432/app
bun install
bun run test
bun run dev   # http://localhost:8080

bun run lesson-proof check lessons/ --fail-on wrong
bun run lesson-proof compare lessons/ reserve/
```

## Technical details

- **On your own files:** `check` prints a JSON report and exits with 1 when a line is wrong. `compare` sets two folders side by side, by kind of mistake.
- **In your own database:** copy `supabase/migrations/20260105090100_proof_and_publish_rule.sql`. It needs a `lesson` table with three columns, named in its first lines.
- **Job service:** the tasks in `src/trigger/` are type-checked but were not deployed. The small worker runs in the same container.
- **Shared cores:** a lesson is a core, the maths, and a theme layer that may not change a number. The 40 lessons use 20 cores.
- **Visitors:** they share one run. Who starts it keeps the buttons until it ends. A finished run is put back after three minutes without a visitor.
- **Model:** the writer answers from stored files. `LLM_GATEWAY_URL` turns on **Write a new one now**, which asks a model for one lesson and proves it.
- **Checker:** the score and the misses are in [docs/QUESTIONS.md](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/lesson-proof-run/docs/QUESTIONS.md).
- **Not included:** video or voice files, sign-in, a judgement of the teaching itself, and a screen for the person who reads unchecked lines.
