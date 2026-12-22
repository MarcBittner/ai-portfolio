# flat-engineering-allocation-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://flat-engineering-allocation-board-demo.tanglement.dev

![allocation board screen](docs/screenshot.png)

Whoever leads engineering at a growing insurer has to decide where each engineer and each coding agent works this quarter. Agents write faster than people can check, and teams that work on their own drift apart. This board shows which initiatives will miss their date, why, and whether the teams' changes still follow the same rules. The insurer, engineers and figures are invented.

## Try it

1. Read the red line: **2 of 5 initiatives will miss their date**.
2. On **Claims intake triage**, press **+** under **Agent lanes**. Weeks needed stays at 10, because one engineer cannot review any more agent work.
3. Under **Who is where**, set **Farah** to **Claims intake triage**. Claims now makes its date.
4. Press **+** twice on **Underwriter assistant**. The headline reads **All 5 initiatives make their date**. Type a reason in **Why this allocation** and press **Record decision**.
5. Under **Check a change before it is built**, set **Calls a language model** to **Vendor SDK directly** and **Identifies a policy by** to **Its own row id**, then press **Check this change**. It names the standard broken and the teams it would now disagree with.

**Draft board update** writes the summary for the board. **Reset sample data** starts over.

## Why it is built this way

- Review hours are the limit, not agents. Each agent lane costs engineer hours to check, more for work that touches money or health data, and those hours come out of hand-written work.
- Teams are checked against each other as well as against the standards. Two changes can each pass alone and still store the same thing two ways.
- Code computes every figure and every verdict. A language model adds one suggested next step, which is dropped if it contains a number or a status claim. Without a model the figures stand alone.
- The forecast is deliberately simple arithmetic, so anyone in the room can argue with its assumptions.

## Technical details

- Django 5 with JSON views, SQLite, gunicorn and WhiteNoise. React 18 and TypeScript, built with Vite. One container.
- Assumptions, set in `src/board/allocation.py`: an engineer writes 10 points a week, can spend up to 24 hours on review, and a fed agent lane adds 8 points.
- Recorded decisions are shared by all visitors and reset on restart. The last 20 are kept.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint.
- Tests: pytest for the forecast, standards, model check and API; Vitest for the board logic.
- Not included: sign-in, real project data, reading standards from a repository.

```sh
docker build -t allocation-board . && docker run -p 8080:8080 allocation-board
```
