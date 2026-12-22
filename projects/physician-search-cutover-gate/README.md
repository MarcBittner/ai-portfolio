# physician-search-cutover-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://physician-search-cutover-gate-demo.tanglement.dev

![review screen: a draft stored procedure blocked for showing physicians who asked not to be contacted](docs/screenshot.png)

Physician recruiters search for doctors and residents through an old ColdFusion page that is being rebuilt on a SQL Server stored procedure and React. A coding agent can write the new procedure in seconds, and someone has to know whether it is safe to ship. This screen runs each draft beside the old page and says which may go out: nobody who asked not to be contacted is shown, nobody silently disappears, and no SQL is built from what a user types. All physicians are invented.

## Try it

1. The page opens on **Review drafts** with **draft1.sql**. It returns exactly what the old page returns and is still **Blocked**: both show physicians who asked not to be contacted.
2. Press the **draft2.sql** card, then **to read** in the *Differences* column. It lost physicians who finish in the year asked for, and residents who live in a state but have no licence there yet.
3. Press the **draft3.sql** card. It is **Blocked** because a sort value chosen by the caller is pasted into the SQL.
4. Press the **draft4.sql** card, then **Sign off these differences**. The status changes from **Needs sign-off** to **Ready to cut over**.
5. Press **Physician search**. It shows the new React search, and under it the people the old page would have shown but must not.

## Why it is built this way

- Matching the old system is not enough, because the old page has its own fault: it checks the old opt-out switch and ignores the newer do-not-contact date. That rule is checked on its own.
- Rules the agent must follow are written in [`AGENTS.md`](src/cutover/AGENTS.md), next to the code. A test fails if a written rule has no check, or a check has no written rule.
- Code decides what is blocked. A person decides only whether an explained difference is acceptable, and a sign-off cannot release a blocked draft.
- The note back to the agent names the rule and the evidence, so the next attempt has something exact to fix.

## Technical details

- Python 3.11 and FastAPI, React 18 and TypeScript built with Vite, T-SQL procedures in [`src/cutover/sql`](src/cutover/sql).
- What runs where: the live page runs the `SELECT` inside each procedure file on SQLite in memory. The tests run the whole procedures on SQL Server 2022 and require the same rows in the same order for every saved search. They also show that the sort parameter in draft3 really does run a second statement.
- The old ColdFusion page is shown but not run. Its query is rebuilt in Python with bound values.
- The four drafts are written by hand to carry typical faults. No model is called.
- Tests: pytest for the gate, the API and SQL Server; Vitest for the screen logic.
- Not included: sign-in, stored sign-offs, contact consent beyond these two fields.

```sh
docker build -t physician-search-cutover-gate . && docker run -p 8080:8080 physician-search-cutover-gate
```
