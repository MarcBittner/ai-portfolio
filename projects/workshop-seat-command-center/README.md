# workshop-seat-command-center

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://workshop-seat-command-center-demo.tanglement.dev

![Month-end forecast by platform and the cost investigation](docs/screenshot.png)

A field engineering team runs the cloud and data platforms behind its product demos and workshops. Before a workshop someone has to create a hundred or more seats, make sure old access is gone and know the bill will fit the budget. This app does those three jobs on one screen. All people, accounts and costs are invented, and nothing connects to a real platform.

## Try it

1. On **Workshop seats**, press **Check and build scripts**. Two checks fail: EU attendees would land in the US account, and Snowflake is already over budget. No script is produced.
2. Open **Spend and forecast**. A rehearsal warehouse went from $35 to $610 a day. Read the root-cause write-up and press **Apply the fix**.
3. Back on **Workshop seats**, set **Snowflake region** to **EU** and press **Check and build scripts** again. All five checks pass, and you get a setup script for 112 seats and a teardown script that removes all of it.
4. Press **Book this workshop**. The month-end forecast at the top rises by the cost of the workshop, $321.
5. Open **Access review** and press **Mark these fixed**. The two accounts of a person who left are closed and **Open access gaps** drops from 8 to 6.

**Reset sample data** starts again.

## Why it is built this way

- **Checks run before any script exists.** Region, seat limit, end date and budget are plain tested rules, so a workshop that breaks one cannot be created by copying SQL off the screen.
- **Setup and teardown come from the same list of seats.** A test checks that every object the setup creates is dropped by the teardown.
- **Every seat expires on its own.** Users get `DAYS_TO_EXPIRY`, warehouses suspend after 60 seconds and each workshop has a credit quota, so forgetting the teardown is cheap.
- **The app writes commands and a person runs them.** A review tool that changes seven platforms by itself would need admin keys to all of them.

## Technical details

- Python 3.11, Streamlit, SQLite (standard library). Forecast and cost investigation are SQL; the query is shown in the app.
- Forecast is month-to-date spend plus the last 7 days' daily average for each remaining day, plus booked workshops.
- `store.py` invented data, `provision.py` checks and Snowflake SQL, `access.py` access rules and commands, `spend.py` forecast and write-up, `app.py` screens.
- Each browser session gets its own in-memory copy, so visitors do not affect each other.
- Tests: pytest for the rules and a Streamlit `AppTest` run of the path above.
- Not included: sign-in, real platform connections, scripts for platforms other than Snowflake. Credit rates and prices are round numbers.

```sh
docker build -t workshop-seat-command-center . && docker run -p 8080:8080 workshop-seat-command-center
```
