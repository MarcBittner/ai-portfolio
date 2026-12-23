# data-team-priority-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://data-team-priority-desk-demo.tanglement.dev

![this sprint's requests with four people's days and the right fix for each](docs/screenshot.png)

A company sells training to skilled trades businesses. Sales, Customer Success, Product, Marketing and Growth all send questions to a data team of four. This desk shows what the team takes in the next two weeks, what waits and why, which customers are slipping before renewal, and what "active learner" means. All data is invented.

The first visit after a quiet spell can take about a minute.

## Try it

1. Open **This sprint**. Each person's days fill up from the top of the ranked queue. In **Not now**, R-10 waits because no decision is named for it.
2. In **Not now**, press **Draft reply** on R-07. You get the message to send the person who asked.
3. Press **Pull into sprint** on R-07. It gets an owner, and a line above the tables says which request it pushed out.
4. Press **Renewals at risk**, then **Write Monday's leadership note**. Open **What was sent to the model**: account codes and totals only. The note says whether a model or the fixed template wrote it. A busy model can take 30 seconds.
5. Press **One definition**. Two teams' counts of active learners sit beside the agreed one, with the SQL behind it.

## Why it is built this way

- A request is ranked by money at stake, how soon it is needed and days of work. One with no named decision is not scheduled unless you pull it in.
- Each request gets the smallest fix that works: a dashboard, an automated job, an AI tool with a person checking, or a one-time answer.
- Metrics are dbt models with data checks, run when the app is built. A failed check stops the build.
- The model never receives account names or learner records. Code rejects a draft that drops or adds an account or a money figure, and uses the template.

## Technical details

- dbt with DuckDB builds the warehouse from seed files: two models and 15 data checks. `dbt/generate_seeds.py` writes the seeds.
- Python 3.11, FastAPI and one page of plain JavaScript. The app reads the warehouse read-only and keeps no visitor state.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Tests run a real `dbt build`, then cover the planner, the risk rule, the definitions and the model checks.
- Not included: sign-in, saved plans, a scheduler, or a connection to a real warehouse.

```sh
docker build -t data-team-priority-desk . && docker run -p 8080:8080 data-team-priority-desk
```
