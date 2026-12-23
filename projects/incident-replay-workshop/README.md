# incident-replay-workshop

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://incident-replay-workshop-demo.tanglement.dev

![a paged incident with its error chart, response buttons and timeline](docs/screenshot.png)

Teams learn on-call badly from slides. Here you take a page for a failing service, choose what to do, and watch each choice cost or save time. Then you see an automated workflow handle the same incidents, and turn your own run into a post-incident review, a talk outline or a workshop guide. All services and numbers are invented.

## Try it

1. With **Checkout is failing after a release** selected, press **Declare the incident**, **Check recent deploys** and **Read the error logs**. The timeline shows a release just before the errors, and 2.22% of the month's error budget is gone at minute 15.
2. Press **Roll back the last release**. The card turns green: resolved at minute 23, with 3.13% of the budget spent.
3. Open **3. Turn it into a lesson** and press **Post-incident review**. It lists what helped, and that no status update was posted.
4. Open **2. Automate the response** and untick **Check evidence before changing anything**. On two of the three incidents the workflow is now slower than a person.
5. Open **1. Run the incident**, choose **Search is timing out** and press **Add more servers**. The burn rate climbs from 120× to 180×, because new servers ask for more database connections.

## Why it is built this way

- Every number comes from replaying the list of choices, so a run can be repeated exactly in front of a room and no visitor changes another's.
- Some obvious fixes do nothing or do harm. A lesson where every button helps teaches nothing.
- The workflow has a switch for its evidence check, so the case for that check can be shown and not just argued.
- The lessons are filled-in templates, not model output. They say only what happened in the run.

## Technical details

- Python 3.11 and FastAPI (`/docs`), one HTML page with plain JavaScript, no build step, no database.
- `sim.py` replays choices minute by minute; `workflow.py` builds the automated response; `teach.py` writes the lessons.
- Tests (pytest, run in CI): only the right change resolves each incident, harmful changes raise errors, the unchecked workflow loses to a person, and the lessons follow the run.
- Not included: real monitoring or paging connections, saved runs, sign-in.

```sh
docker build -t incident-replay-workshop . && docker run -p 8080:8080 incident-replay-workshop
```
