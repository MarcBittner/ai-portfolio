# carrier-delivery-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://carrier-delivery-bench-demo.tanglement.dev

![delivery bench screen](docs/screenshot.png)

A forward deployed team on a property and casualty insurance platform gets asked for new lines of business, new states and whole conversions from old systems. Someone has to answer "yes, by this date" without overloading the engineers already on other carriers. This demo turns the sales note into requirements, fits the hours onto the team, and shows which manual step to automate to make the date. All people, carriers, hours and history are invented.

## Try it

1. Press **Reset sample data**. The cards under **Can we say yes?** show Harbor Mutual 2 weeks late, Prairie Farm Mutual 1 week late and Coastal Indemnity on time.
2. In **Carrier requests**, with **Harbor Mutual** selected, press **Fit to bench**. It reads **Not by Feb 8**, names who would do each requirement and outlines their weeks on the bench.
3. Under **Where delivery time goes**, press **Mark automated** on **Key rate tables in from filing spreadsheets** and on **Re-check sample premiums by hand**. Press **Fit to bench** again. It now reads **Yes**.
4. Press **Commit to bench**, select **Prairie Farm Mutual** and press **Fit to bench**. With Harbor on the bench it is 2 weeks late. Tick **Move product feature work out of the way** and fit again: 1 week late, and the hours of product work it costs are shown.
5. Press **Show scope draft** for the in-scope list, acceptance criteria and open questions to send to Sales.

## Why it is built this way

- An open question is estimated at its largest answer, so a date promised early can only get better as the carrier answers.
- Requirements come from fixed rules over the note, not from a language model. Each one quotes the sentence that asked for it, and the same note gives the same scope.
- The planner fills free hours by skill and caps one person at 20 hours a week on one requirement, so a plan never rests on one person doing nothing else.
- Moving product work is a choice the lead makes and sees priced in hours. It is never done silently.
- Commits take a database lock, so two people cannot book the same free hour.

## Technical details

Python 3.11, FastAPI and PostgreSQL through psycopg, with a single page of plain JavaScript. SQL does the bench rollup (`sql/board.sql`) and the bottleneck ranking with a window function and a median (`sql/bottlenecks.sql`). The planner and the requirement rules are plain Python (`planner.py`, `catalog.py`). The container runs its own throwaway PostgreSQL and loads the sample data on start.

Tests run against a real PostgreSQL and cover note extraction, estimates, the planner's skill and weekly limits, commit and undo restoring the bench exactly, and refused input.

Not included: sign-in, per-visitor data (everyone shares one bench), dependencies between requirements, holidays and time zone overlap.

```sh
docker build -t carrier-delivery-bench . && docker run --rm -p 8080:8080 carrier-delivery-bench
```
