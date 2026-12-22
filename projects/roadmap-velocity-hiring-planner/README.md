# roadmap-velocity-hiring-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://roadmap-velocity-hiring-planner-demo.tanglement.dev

![roadmap forecast screen](docs/screenshot.png)

A software manager is asked whether one team can deliver the roadmap. This demo answers it for a team building supply chain products: handheld scanning, wave picking, ERP sync and label printing. It compares each roadmap item with what the team has actually delivered per sprint, shows which dates will be missed, and shows what a hire, a move or a deferral would change. The team, customers and numbers are invented.

## Try it
1. Read the red bar: **1 customer promise will not be kept on this plan**. In row 4, *Two-way ERP sync for purchase orders* is due Apr 9, 2027, forecast May 7, 2027, and held up by Integrations.
2. Under **Trade-offs**, press **Apply** next to *Hire one Integrations engineer to start in sprint 4*. Row 4 changes to *At risk* and the bar says every customer promise holds.
3. Under **Status report for leadership**, press **Save as sent**.
4. In row 6, *Demand forecast screen for planners*, press **Defer**. Row 7 changes to *On track*, and the report now lists both items under *Changed since the last report*.
5. Under **Team capacity and velocity**, use the list next to *Priya* to move her to *Integrations*. Two customer promises now fail, because Mobile loses half its strength. Press **Reset sample data** to start over.

The first start after a quiet spell can take a minute.

## Why it is built this way
- Forecasts use story points delivered per engineer over the last six sprints, not estimates of available hours. The slow run uses the second worst of those sprints, so one good month cannot hide a risk.
- A new hire adds nothing before sprint 4 and then ramps over four sprints. A moved engineer works at half speed for three. Without this, hiring and moving look free.
- Every trade-off is calculated by running the forecast again with that one change, so its stated cost is what the plan will show after you apply it.
- The status report is written from the same numbers as the table. It is not typed, so it cannot disagree with the plan.

## Technical details
- C# on ASP.NET Core 8 minimal APIs, with parameterised SQL through MySqlConnector.
- MariaDB (MySQL compatible). The container starts its own, or uses `DATABASE_CONNECTION` when set. Data resets on restart.
- React 18 and TypeScript, built with Vite and served by the API.
- `src/Planner/Domain` holds the forecast, trade-off and report logic with no database or web code.
- Tests: xUnit for the forecast rules and for the API against a real MariaDB, Vitest for the screen logic. CI runs both.
- Not included: sign-in, several teams, import from an issue tracker, one-on-ones and reviews.

```sh
docker build -t planner . && docker run -p 8080:8080 planner
```
