# analytics-platform-enablement-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://analytics-platform-enablement-desk-demo.tanglement.dev

![access request queue with each request checked against the access matrix](docs/screenshot.png)

Many teams share one Snowflake data warehouse and the tools on top of it, and someone has to look after how they are used: who gets in, what it costs, what broke overnight and whether people get value from it. This desk puts those four jobs on one screen. All people, numbers and jobs are invented.

## Try it

1. On **Access requests**, press **Grant** on REQ-104 (ACCOUNTADMIN). It is refused, because the access matrix does not list that role for that team.
2. On REQ-102, choose **Compliance officer** under **Approved by…** and press **Grant**. The Snowflake `GRANT ROLE` statement appears in the change log. Then press **Remove access** beside SYSADMIN in the access review.
3. Open **Cost and licenses** and press **Write monthly review note**. It asks the Data Science lead about a jump in credits and lists idle Sigma seats before renewal.
4. Open **Overnight failures**. Press **Restart job** on INC-503: its runbook says a restart will not fix it. Press **Restart job** on INC-501: it restarts.
5. Open **Adoption report** for the weekly summary to send to leadership. Press **Reset sample data** to start again.

## Why it is built this way

- The access matrix is data, and every grant is checked against it in code. A role that is not listed cannot be granted by pressing a button.
- Credits are charged to the team named in the query tag, then to the warehouse owner. What neither explains is shown as unattributed, not spread across teams.
- A job may be restarted only when a reviewed runbook says it is safe. An unknown error gets escalated, and a drafted runbook does not count as coverage until someone reviews it.
- Statements are shown and logged, never run. A person reviews what would change.

## Technical details

- Python 3.11, FastAPI, DuckDB. The access review, cost attribution, license and triage logic is SQL in `src/enablement/queries.sql`.
- The page is plain HTML and JavaScript with no build step.
- Data is held in memory, shared by visitors and reset on restart.
- Tests cover the matrix rules, the access review, attribution totals, restart rules and the pages.
- Not included: a connection to Snowflake, Sigma or Looker, sign-in, and approval by the approver in person (the screen records who was named).

```sh
pip install -e . && python -m enablement   # then open http://localhost:8080
```
