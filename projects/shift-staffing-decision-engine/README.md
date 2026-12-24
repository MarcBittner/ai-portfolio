# Shift staffing decision engine

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shift-staffing-decision-engine.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Bun](https://img.shields.io/badge/Bun-000000?logo=bun&logoColor=white)](https://bun.sh)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Effect](https://img.shields.io/badge/Effect-3-black)](https://effect.website)

A nurse calls out sick before the night shift, and the charge nurse has to decide who moves
over from another unit or who gets called in. This app reads the note, recommends
who should cover, and shows why the others were not picked. The charge nurse approves or overrules it.

**Live demo: [shift-staffing-decision-engine.demo.tanglement.ai](https://shift-staffing-decision-engine.demo.tanglement.ai)**

The hospital and the people in it are invented.

![Intensive Care is one nurse short and the page recommends a float, with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shift-staffing-decision-engine/docs/main.webp)

## Try it

1. Keep **ICU sick call** selected. Press **Read the note**, then **Confirm and recalculate**. Intensive Care drops to "4 of 5 needed", and the page recommends floating Ivan Petrov from Step-Down.
2. In the options below, press **Choose** for *Call in Arlo Finn*. It is refused: he has had 7 hours of rest and the minimum is 10.
3. Type a reason of 10 characters or more in **Reason for overriding (required)**, then press **Choose** for *Float Farah Aziz*. Intensive Care goes to "5 of 5 needed", Step-Down goes from 4 nurses to 3, and the choice is in the decision log. **Approve** on the recommendation fills the gap the same way.
4. Press **Move the engine can run**, then **Read the note** and **Confirm and recalculate**. Floating Hana Sato to Med-Surg is tagged "Engine can run this", because it costs nothing extra and Step-Down keeps a spare nurse.
5. Write your own note, such as `Two discharges from tele, three admits to ICU`. **Reset** puts everything back.

## What it does

| Part | What it does |
|---|---|
| What just changed? | Turns a note into proposed changes. Nothing happens until you confirm |
| The house right now | Nurses on each unit against the number its patients need |
| Recommendation | One pick for each gap, its reasons, the option it beat, and who has to approve it |
| Overrule it | The other options, with cost, arrival time and what held them back |
| Decision log | What was followed or overridden, with the written reason |
| Can it be trusted? | Safety check over generated shifts, and each hand-written case |

## How the AI is kept honest

- **The model reads, rules decide.** A language model can turn the note into proposed changes, but it never picks who works. The same shift gets the same answer.
- **The note is the evidence.** Code drops a change about a unit or person the note does not mention, and a sick call the note denies. "Ana did not call out sick" changes nothing.
- **There are two kinds of "no".** Skill sign-off, rest, the weekly hour cap and the sending unit's patient ratio cannot be overridden. Float rotation and orientation are policy, so a written reason is enough.
- **Automation has a stated limit.** A free move that leaves the sending unit a spare nurse could run without a person. Moves into critical care and call-ins need the charge nurse. Agency spend needs a director.
- **It works without the model.** If no model answers, the built-in rules read the note and the page says so.

![A call-in is refused because the nurse has had only 7 hours of rest](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shift-staffing-decision-engine/docs/override.webp)

## Architecture

```mermaid
flowchart LR
  B[React page: notes and decisions in this tab] -->|/api/note| R[Note reader]
  R -->|optional| M[Language model]
  M --> K[Check against the note]
  R --> K
  K -->|proposed changes| B
  B -->|/api/plan, /api/decide| P[Replay in order]
  P --> E[Rules, scores, approval level]
  E --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Bun, with Effect for checked requests, typed errors and the model timeout |
| Page | React 18 |
| AI | Any service with a `/v1/chat/completions` endpoint |
| Tests | `bun test`, and an eval command |

## Run it

Needs Bun. Open http://localhost:8080 after the last command.

```bash
bun install
bun run typecheck
bun test
bun run eval
bun run build
bun run start
```

## Technical details

- **State:** the server keeps no visitor data. Each browser tab holds its notes and decisions and sends them with every request. The server replays them in order and checks each decision on the shift as it was then, so a filled gap cannot be filled twice. Reloading starts clean.
- **Ranking:** units with the tightest ratio are filled first, and each gap takes the allowed option with the lowest penalty. The result is not always the best plan.
- **Arrival:** a nurse counts on the unit as soon as the decision is accepted. The log shows how long they take to arrive.
- **Checks:** the safety check looks at 300 generated shifts under three priority settings with code separate from the engine's own block list. Neither it nor the hand-written cases score the live model or real outcomes.
- **Model:** set `LLM_GATEWAY_URL`. It gets the note text and 60 seconds.
- **Limits:** the built-in reader knows common phrases only, first names, and one-digit counts. The ratios and penalty weights are examples, not a staffing policy.
- **Not included:** sign-in, a database, a link to a scheduling system, and tuning from past overrides. The approval levels are labels; the app does not check who presses the button.
