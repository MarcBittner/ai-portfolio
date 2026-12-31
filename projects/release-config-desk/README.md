# Release and configuration desk

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a new version of a trading platform moves to the next environment: see which versions and
settings change, what each setting does, what stops the deployment, and get the documents to run it.

**Live demo: [release-config-desk.demo.tanglement.ai](https://release-config-desk.demo.tanglement.ai)**

The platform, its components and every value are made up. Nothing is deployed from the page.

## Try it

Press **Take the tour**, or:

1. Press **Check this release**. QA to Staging is blocked: a missing partner version and looser limits.
2. Choose `risk-service` 3.8.0 and set the three flagged values back under **Settings in the target**.
3. Read the release notes, Ansible variables, runbook and SQL.
4. Pick Staging to Production. A restart between 09:30 and 16:00 Eastern on a weekday is refused.

## What it checks

| Check | Rule |
|---|---|
| Versions | A component's minimum partner versions are in the release |
| Missing settings | A setting introduced by a new version has a value |
| Ranges | Numbers stay inside their limits |
| Environment settings | Endpoints, database hosts and core pinning never travel between environments |
| Looser limits | Need a second person's approval |
| Trading hours | No Production restart from 09:30 to 16:00 Eastern, Monday to Friday (holidays not known) |

## Limits

Python and FastAPI, with the platform held in one Python file. The Ansible variables, runbook and
MariaDB script are generated text for review; none of them is run here, and there is no database.

## Run it

```sh
pip install -e '.[dev]'
pytest
uvicorn releasedesk.app:app --app-dir src
```
