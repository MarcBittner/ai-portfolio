# Workshop Seat Command Center

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://workshop-seat-command-center.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team that runs data platforms for product demos has to set up a hundred or more
workshop seats, clear out old access and stay inside the monthly bill. This app checks a
planned workshop, writes its Snowflake scripts, lists access gaps and forecasts spend.

**Live demo: [workshop-seat-command-center.demo.tanglement.ai](https://workshop-seat-command-center.demo.tanglement.ai)**

All people, accounts and costs are invented, and the app connects to no real platform.

![Workshop seat form with the month-end forecast above it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workshop-seat-command-center/docs/main.webp)

## Try it

1. On the **Workshop seats** tab, press **Check and build scripts**. Two checks fail: attendees in the EU would land in the US account, and Snowflake is already forecast over budget.
2. Open the **Spend and forecast** tab. One rehearsal warehouse went from about $35 to $610 a day. Read the write-up and press **Apply the fix**.
3. Return to **Workshop seats**, set **Snowflake region** to EU and press **Check and build scripts** again. All five checks pass, and a setup script for 112 seats appears with its teardown script.
4. Press **Book this workshop**. The month-end forecast rises by the cost of the workshop, $321.
5. Open the **Access review** tab and press **Mark these fixed**. The two rows of a person who left drop off the list, and open access gaps fall from 8 to 6.

**Reset sample data** reloads the invented data; the form keeps your choices.

## What it does

| Tab | What it does |
|---|---|
| Workshop seats | A form for the workshop, five checks, then the setup and teardown scripts |
| Access review | Open gaps by severity, the command for each group, and a button that marks a group fixed |
| Spend and forecast | Month-end forecast by platform, four resources ranked by change in cost with the largest rise first, a written cause and a fix |

The access review applies five rules: a leaver still active, an admin without MFA, a workshop seat past its end date, an access key older than 90 days, and an active admin idle for more than 90 days.

## Why it is built this way

- **A new workshop code gets no script until all five checks pass.** The checks cover the code, the seat count, the length and start date, the region and the Snowflake budget. The limit: once a code is booked it is not checked again, so a changed plan under that code gets scripts unchecked.
- **The teardown drops what the setup creates.** Both are built from one list of seats, and a test compares the users, roles, database, warehouse and resource monitor. It names objects from the code, the seat total and the seat types, so keep each teardown with its own setup.
- **New seats carry their own expiry.** Each new user gets `DAYS_TO_EXPIRY`, counted from the app's fixed date of 18 December 2026. The warehouse, database, roles and resource monitor stay until the teardown. The warehouse is set to suspend after 60 seconds idle and has a credit quota.
- **The app writes commands and a person runs them.** It holds no platform client or key. The limit: marking a group fixed only hides its rows here, and nothing changes on a platform.

![Five checks and the setup script for 112 seats](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workshop-seat-command-center/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Streamlit app]
  S --> P[Checks and SQL scripts]
  S --> A[Access rules]
  S --> F[Forecast and cost queries]
  P --> D[(SQLite in memory)]
  A --> D
  F --> D
```

## Stack

| Layer | Choice |
|---|---|
| App and screens | Python, Streamlit, pandas |
| Data | SQLite from the standard library, held in memory |
| Output | Snowflake SQL, plus a command for each access gap |
| Tests | pytest on the rules, and a Streamlit app test of the main path |

## Run it

Needs Python 3.11 or newer. Open the address Streamlit prints.

```bash
pip install -e ".[dev]"
pytest
streamlit run src/workshopcc/app.py
```

## Technical details

- **Forecast:** spend so far this month, plus the daily average of the last 7 days for each remaining day, plus booked workshops. A booked workshop counts toward December whatever its start date.
- **Fix:** applying it lowers the Snowflake forecast to a set daily cost for that warehouse. The `ALTER WAREHOUSE` statements are shown, not run.
- **Workshop limits:** for a new code, up to 250 seats and 14 days. A code is 3 to 21 capitals, digits or underscores and starts with a letter.
- **Data:** each browser session gets its own copy in memory, and **Reset sample data** builds a fresh one.
- **Privacy:** the app has no sign-in and asks for no personal details.
- **Not included:** real platform connections, and setup scripts for platforms other than Snowflake. Credit rates and prices are round numbers.
