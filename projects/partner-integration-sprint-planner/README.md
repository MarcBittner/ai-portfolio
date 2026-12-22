# partner-integration-sprint-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://partner-integration-sprint-planner-demo.tanglement.dev

![sprint planner screen](docs/screenshot.png)

A software manager at a payments company runs three teams: payment web services, sanction screening and partner integrations. This planner shows whether the current sprint plan can work, who is carrying too much, and which roadmap objective will miss its date. The data is invented.

## Try it

1. Press **Reset sample data**. **Problems in this sprint plan** reads 3, and **Bank partner payments live** is **Late by 1 sprint**.
2. Press **Plan sprint by priority**. Problems reads 0 and all four objectives are **On time**. Blocked items stay out, each with its reason.
3. In **Work plan**, set **Delegated to** on **PAY-101** to **Marco**. He now has more points than room, and two objectives slip by a sprint.
4. In **Team capacity this sprint**, set Lena's **Days available** to **6**. The screening objective reads **No date: SCR-201 fits nobody**, because only she could take an item that size.

## Why it is built this way

- One set of rules fills this sprint and forecasts the later ones, so the roadmap dates follow from the work plan. Nobody types a date in.
- An item is planned only after the item it needs, and only if an engineer on its team has room. The result can be read and argued with line by line.
- Manual delegation is allowed to overload someone. The board reports it instead of refusing, because a manager sometimes does it on purpose.

## Technical details

- C# on .NET 8, ASP.NET Core minimal API. SQLite through Microsoft.Data.Sqlite with parameterised SQL, keys and checks.
- One static HTML page with plain JavaScript. No front-end build.
- Capacity is days available times 0.8 points. A sprint is two weeks. The forecast looks 12 sprints ahead.
- xUnit tests cover the planning rules and the API, and run in CI.
- One Docker image. Data resets on restart, and visitors share it.
- Not included: sign-in, more than one program, import from a work tracker, splitting an item between people. A production version would use SQL Server.

```sh
docker build -t sprint-planner . && docker run -p 8080:8080 sprint-planner
```
