# yard-premarshal-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://yard-premarshal-desk-demo.tanglement.dev

![tonight's moves and the yard block](docs/screenshot.png)

At a container terminal, a truck arrives for one box and finds two others stacked on it. Each has to be lifted off while the truck waits. This tool shows the night shift planner which boxes to move before the gate opens, where to put them, and what that saves. It first cleans the messy data a terminal system sends. All containers, truckers and times are invented.

## Try it

1. Press **Reset shift**. The top row shows 15 truck pickups and 24 rehandles at the gate if nothing moves.
2. On the first job press **Show in yard**. The stack to dig out is outlined in red and the stacks that receive boxes in dashed green.
3. Press **Accept moves** on that job. **rehandles left with accepted moves** drops from 24. On the next job choose **No crane free tonight** and press **Skip**.
4. Open **Terminal data** and press **Load rows**. The good row moves that truck to 06:10. The bad row appears under **Held back from the plan** with its reason.
5. Open **Did it pay off**. It counts accepted and skipped jobs and the truck-minutes saved. Change **Minutes a truck waits per rehandle** to use your own figure.

## Why it is built this way

- A box is only moved onto a stack where nothing leaves sooner, so tonight's fix cannot create tomorrow's problem.
- Bad rows are held back with a reason, not guessed at. A mistyped container number fails its check digit (ISO 6346) in SQL.
- The saving is measured by replaying tomorrow's pickups on the yard before and after. It is not a sum of the recommendations.
- The planner decides. A skip needs a reason, so the reasons show where the data or the rules are wrong.

## Technical details

- Python 3.11 and FastAPI (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL. The screen is plain HTML and JavaScript.
- Extracts land as text. `load_yard.sql` and `load_appointments.sql` normalise, validate and de-duplicate them; a rebooking replaces the earlier row.
- `rules.py` is the planner: a greedy choice of the nearest safe stack. It does not search for the best possible set of moves.
- One Docker image that starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest for the yard rules and, against a real PostgreSQL, for the data cleaning and the API. Both run in CI.
- Not included: a live terminal system connection, crane travel planning, sign-in, more than one yard block.

```sh
docker build -t yard-premarshal-desk . && docker run -p 8080:8080 yard-premarshal-desk
```
