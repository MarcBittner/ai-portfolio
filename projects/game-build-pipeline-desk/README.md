# game-build-pipeline-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://game-build-pipeline-desk-demo.tanglement.dev

![failures ranked by build hours lost](docs/screenshot.png)

A game studio builds every change for consoles, PC and phones. A build that fails two hours in costs a night, and the person who runs the build team has to know what to fix first. This desk ranks the failures by hours lost, moves a check for one of them to the start of the build, and shows whether tonight's builds will finish before the team starts work. The games, partners, times and costs are invented.

## Try it

1. Read **What is costing the most build time**. The first row is `Console SDK version mismatch`. Press **Add check before full build** on that row. The button changes to `Check added`.
2. Under **Submit a change**, choose **Game** `Ember Vault` and **Break it with** `Console SDK version mismatch`, then press **Run the pipeline**. PS5, Xbox and Switch stop after 4 minutes at Validate. Windows passes and gets a stored artifact.
3. Under **Tonight's full rebuild**, the last build finishes at 08:37, which is too late. Tick **Shared asset cache**. It now finishes at 03:46 for $210 more a month. Compare that with choosing 6 **Windows build agents** instead.
4. On the first row press **Draft postmortem** to get the impact, latest occurrences and action filled in.
5. Under **Latest builds and artifacts**, press **Home studio** on a passed build to send it. Failed builds have nothing to send.

**Reset the data** puts everything back.

## Why it is built this way

- Failures are ranked by build hours lost, not by count. A rare failure at packaging can cost more than a common one at the start.
- A cause is found by matching the log text, so the same rule works on a new log and can be read and argued with.
- A new check moves the failure to Validate. Turning a repeated failure into an early check is how a team stops reacting to it.
- The night plan is a real schedule: each job goes to the first free agent, iOS only to a Mac. Adding agents and caching can be compared before spending money.

## Technical details

- Python 3.11, FastAPI, and one page of plain HTML and JavaScript. One container, no database.
- `catalog.py` holds the invented games, stages and failure signatures. `pipeline.py` runs builds, sorts failures and writes the postmortem and Jenkinsfile. `schedule.py` plans the night.
- A full rebuild is modelled as cooking three times the assets of a single change. With the cache, only the first platform of each game cooks everything.
- State is held in memory, is shared by all visitors and resets on restart.
- Tests cover log classification, the early check, ranking, sending artifacts, refused input and the schedule.
- Not included: a real engine, Perforce, Jenkins or console tools, sign-in, and stored files. The Jenkinsfile is shown, not run.

```sh
docker build -t game-build-pipeline-desk . && docker run -p 8080:8080 game-build-pipeline-desk
```
