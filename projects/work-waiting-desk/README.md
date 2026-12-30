# Work waiting desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://work-waiting-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

Internal work often waits at one step while people blame another. This app reads a log of step
times, names the step with the most waiting, checks the open items at that step by rule and leaves
the exceptions to a person.

**Live demo: [work-waiting-desk.demo.tanglement.ai](https://work-waiting-desk.demo.tanglement.ai)**

All processes, people, companies and figures are made up.

## Try it

1. Pick **Finance**, **Operations** or **Clinical** and press **Measure where it waits**.
2. Press **Run the check**. Approve or send back the held items, then **Build the handoff**.
3. Press **Work it out** for a projection of the effect.
4. Paste your own log (`item,step,ready,started,done[,returned]`) and press **Find the slow step**.

## How it works

- Waiting is `started - ready`, summed per step with one SQL query on an in-memory SQLite table.
  The page shows the query.
- The checks are plain rules in [`core.py`](src/wwd/core.py). No AI model is called.
- The handoff holds only items that passed the rules or that a person approved. It is shown on the
  page as JSON and is not sent anywhere.
- The effect figures are a projection with the assumption written beside them.

## Limits

History is in calendar hours, so nights and weekends count as waiting. The app keeps nothing and has
no sign-in. A real version needs connectors to the source and destination systems.

## Run it

`./run.sh serve` for the app, `./run.sh test` for the tests. Python 3.11, FastAPI.
