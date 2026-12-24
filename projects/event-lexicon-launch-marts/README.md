# event-lexicon-launch-marts

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://event-lexicon-launch-marts-demo.tanglement.dev

![the launch report held because four tracking faults shipped](docs/screenshot.png)

A mental health benefit adds group sessions, and Product wants to know how the launch went. The app sent some sign-up events under the wrong name, left out a field, sent some twice and included text a member typed about why they wanted support. This demo finds those faults, holds the launch report until the dbt tests pass, and shows what Engineering has to change. All data is invented.

## Try it

1. Read the red line under **Release 1 (as shipped)**: Mixpanel has fewer sign-ups than the booking service has seats. The table lists each fault by platform.
2. Press **Release 2 (tracking fixed)**. The line turns green and section 2 shows the report by employer. The smallest employer's counts read **withheld**.
3. In section 4 press **Add requirement** with the values already filled in. It is sent back for the event name and for `support_reason`.
4. Change **Event name** to `group_session_rated` and **Properties** to `session_id, platform`, then press **Add requirement**. The event joins the lexicon table.
5. In section 5 press **Review model** to see what is wrong with the sample SQL. Below it, the old sign-up table stops matching the booking service after cutover.

## Why it is built this way

- The launch report comes only from a tested mart. A failing test holds it, so nobody quotes a number that is missing a third of the sign-ups.
- The booking service is the count of record. Comparing events with it catches a renamed event that looks fine inside Mixpanel.
- Groups under 11 sign-ups are withheld in the mart itself, so every Explore and export inherits the rule.
- The lexicon is a dbt seed. The tracking requirement and the test that enforces it read the same list.

## Technical details

- A dbt project: sources, staging, marts and a legacy model, `schema.yml` tests and three singular tests. LookML view and Explore in `looker/`.
- DuckDB stands in for Snowflake. The running app executes the same model and test SQL directly, without the dbt process, to stay small. CI runs real `dbt seed`, `run` and `test` and checks that both find the same failing rows.
- Python 3.11, FastAPI (`/docs`), one static page. `/api/context` writes certified table and column definitions from `schema.yml`.
- Tests cover the hold and release of the report, requirement and model convention checks, small-group withholding, LookML fields and the dbt comparison.
- Not included: a real Mixpanel, Iterable, Snowflake or Looker connection, sign-in, and storage. Added requirements are shared by visitors and lost on restart.

```sh
docker build -t event-lexicon-launch-marts . && docker run -p 8080:8080 event-lexicon-launch-marts
```
