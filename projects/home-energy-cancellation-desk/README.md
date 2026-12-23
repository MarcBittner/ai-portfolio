# home-energy-cancellation-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://home-energy-cancellation-desk-demo.tanglement.dev

![three teams reporting three cancellation rates beside the agreed one](docs/screenshot.png)

A company that sells home solar, batteries and heat pumps loses some customers between signature and install. Finance, Consumer and Operations each report a different cancellation rate, and nobody knows which open project to rescue first. This desk gives one agreed number, ranks who to call, and shows when the prediction model has gone stale. All data is invented.

## Try it

1. Press **1. Shared numbers**. Finance says 22.7%, Consumer 20.7%, Operations 3.1% and the agreed definition 22.3%. Open **Show SQL** on any card to see which projects it counts.
2. Press **2. Who to call**. Open projects are ranked by risk times contract value, each with its reasons. Change **Calls the team can make** to 30 and the expected value kept rises. Press **Mark called** on the first row.
3. Press **3. Model health**, then **Load recent projects**. Permit waits and financing send-backs have shifted and the live model scores worse.
4. Press **Retrain**, then **Promote retrained model**. The live model changes from v1 to v2.
5. Press **4. Data checks**, then **Load partner file**. 34 rows are accepted and 6 are held, each with the broken rule and the team that fixes it.

**Reset sample data** puts everything back. Visitors share one copy of the data.

## Why it is built this way

- Each team's definition is a named SQL query over one table. An argument about the number becomes a difference between two short queries, and the card counts the projects on each side.
- The model is a logistic regression on five inputs. A caller needs to see why a project is on the list, and each reason comes straight from the model's weights.
- It is scored on projects signed after the ones it learned from, which is how it would be used.
- A retrained model goes live only if it beats the current one by 0.01 AUC with no worse error. The server enforces this, not the button.

## Technical details

- Python 3.11, FastAPI (`/docs` lists the API), scikit-learn, NumPy, and SQL on an in-memory SQLite table. Plain JavaScript front end.
- `data.py` makes the projects from a fixed seed. `metrics.sql` holds the definitions, `model.py` the model, drift measure and scoring, `contracts.py` the data rules and what reads each column.
- Tests cover the difference between definitions, the call list against random calling, the retrain and release check, and the held rows.
- Not included: sign-in, a warehouse, scheduled retraining. The share of projects a call saves is an input you choose, not something measured.

```sh
docker build -t home-energy-cancellation-desk . && docker run -p 8080:8080 home-energy-cancellation-desk
```
