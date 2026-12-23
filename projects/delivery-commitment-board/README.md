# delivery-commitment-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: <https://delivery-commitment-board-demo.tanglement.dev>

![commitment board screen](docs/screenshot.png)

An engineering director for a patient texting platform has to know which of the quarter's promises will slip, early enough to say so. This board forecasts each one from the team's workload and the work it waits on, and drafts the notice to partner teams. It also shows systems nobody owns and people with no growth goal. The teams, people and work are invented.

## Try it

1. Press **Reset sample data**. Three commitments show **Will miss**, and the **Why** column names what each one waits on.
2. Click **Reminders timed from the clinic schedule**, then **Draft notice with AI**. You get a note that moves it from week 10 to week 11. Nothing is sent. The first draft can take some seconds.
3. Under **Try a staffing change**, leave **from** as Applications and **to** as Clinical Integrations, and press **Move engineer**. No commitment shows **Will miss** any more, and three show **At risk**.
4. Click the same commitment again, type a reason in **Reason** and press **Renegotiate date**. The row shows the new week and the old one, with the weeks of notice given.
5. Under **Systems and owners**, pick **Jo** for **Carrier delivery receipts**. Under **Growth goals**, type a goal for Jo and press **Save goal**. Both counts at the top go down.

## Why it is built this way

- Forecasts are calculated from effort, team size and dependencies, not typed in, so a status cannot be more hopeful than the plan.
- A dependency delays the work that needs it, even across teams. That is where most surprises come from.
- A new date that would be missed again is refused, and the notice given is recorded.
- A language model writes the notice and code checks it: the work named, both weeks stated, no other week, nothing claimed as shipped. A failed draft, or a model that is down, gives a standard template, and the screen says which one you are reading.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL.
- React 18 and TypeScript, built with Vite.
- Forecast rule: each team works one commitment at a time in priority order; one starts when the team is free and everything it needs is finished.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL and Vitest for the screen logic, both run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, editing the list of commitments, holidays and part-time capacity, sending messages.

```sh
docker build -t delivery-commitment-board . && docker run -p 8080:8080 delivery-commitment-board
```
