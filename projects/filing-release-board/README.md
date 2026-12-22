# filing-release-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://filing-release-board-demo.tanglement.dev

![release plan with capacity, items, defects and blockers](docs/screenshot.png)

A manager of a team that builds state filing software has to say what fits in the next release, what does not and why, and whether it is safe to ship. This board answers all three on one page. It plans the work against developer and QA days, shows what blocks the release, and refuses a "go" until those blockers are cleared. The teams, people and work are invented.

## Try it

1. Press **Reset sample data**, then **Go**. It is refused: the list under **Blockers** shows unreviewed work, untested work and two serious defects.
2. Set **Acting as** to **Developer**. Press **Fix D-41**, **Fix D-42**, then **Record review** on F-102.
3. Set **Acting as** to **QA lead** and press **Pass QA** on F-101 and F-102. **Blockers** now reads *Nothing blocks this release*.
4. Set **Acting as** to **Senior manager**, type a **Decision note** and press **Go**. The call is recorded with its time.
5. Press **Vendor delivered** on F-105. F-105 joins the release, F-108 drops out because QA is full, and the recorded go is cleared. Then set **Team** to **Bureau monitoring team** to see a second team with only its own work.

## Why it is built this way

- QA days are a limit of their own. A plan that only counts developer days promises work that nobody has time to test.
- Items are taken in priority order, and each one left out carries its reason, so the concern can be raised before the sprint starts and not after.
- Any change to the release clears a recorded go. A decision should not outlive the plan it was made on.
- Team isolation is done by the database (SQL Server row-level security), not by a filter in each query, so a forgotten filter cannot show another team's work.

## Technical details

- C# and ASP.NET Core 8 minimal REST API, Angular 20 with TypeScript.
- Two stores behind one interface: SQL Server 2022 (used when `ConnectionStrings__Sql` is set) and an in-memory store. The live demo runs on the in-memory store, so its data resets on restart, and visitors share it.
- SQL Server schema with composite keys by team, foreign keys, check constraints, a filtered index on open defects and a row-level security policy.
- Planning and readiness rules are plain C# with no database or web code, in `Rules.cs`.
- Tests (xunit): the planning rules, the release check, role refusals over HTTP, and both stores against a real SQL Server 2022 in CI, including an attempt to read and write another team's rows.
- Not included: sign-in. **Team** and **Acting as** are chosen on screen, and the server enforces what each role may do but not who you are. No schema migrations.

```sh
docker build -t filing-release-board . && docker run -p 8080:8080 filing-release-board
```
