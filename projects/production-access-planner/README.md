# production-access-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://production-access-planner-demo.tanglement.dev

![Risk ranked changes and how much routine work they would block](docs/screenshot.png)

At a small company that looks after other businesses' money, many people can reach production systems they rarely touch. Taking access away is risky too, because someone may be unable to do their job on a bad day. This demo reads 90 days of access logs, ranks the changes that remove the most risk per day of work, and then checks them against later activity to show who would be blocked. All people and events are invented.

## Try it

1. Open the page. The four tiles show how many permissions are used, how much risk the plan removes, and **routine actions that would be blocked** (2).
2. Under **1. Fix first**, read the table. **Points per day** sets the order, and the cloud role change **Waits** because it costs the most for what it removes.
3. Under **Routine work that would be blocked**, press **Allow on request** on each row. The blocked tile drops to 0, and the two unusual actions stay stopped.
4. Drag **Engineer-days available** to 15. The cloud change becomes **Do now** and one more routine action appears as blocked: a check of a signing secret.
5. Under **Log history to learn from**, press **14 days**. A shorter history removes more access and blocks more routine work.

## Why it is built this way

- **The rules learn from days 1 to 60 and are tested on days 61 to 90.** A plan tested on the same logs it was built from can never fail.
- **Unusual events never teach the planner.** Use after someone left, a bulk export with no ticket or a night-time change with no ticket does not count as a need.
- **Rare work goes on request, not back to standing access.** A one-hour approval keeps the outage fix possible.
- **No language model decides access.** Plain rules give the same answer every time and a person can check each one.

## Technical details

- TypeScript throughout: a Node 22 HTTP server with no web framework, and a React 18 front end built with Vite.
- `src/world.ts` generates the logs, `src/plan.ts` ranks the changes and replays them, `GET /api/plan` returns the result.
- The SQL shown is PostgreSQL `REVOKE` statements for review. Nothing is executed.
- Tests (Vitest) cover the replay, the on-request rules, the unusual-event rules, the day budget and input limits.
- Not included: real log ingestion, sign-in, or applying changes. The day estimates and impact scores are assumptions written in the code.

```sh
docker build -t production-access-planner . && docker run -p 8080:8080 production-access-planner
```
