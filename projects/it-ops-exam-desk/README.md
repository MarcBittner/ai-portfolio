# An IT operations desk for a small bank's exam requests

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://it-ops-exam-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An examiner asks whether access is removed on time, patches are applied, backups restore and
vendors are reviewed. Here a request closes only when the month's records show no gap, and the
evidence is written from those records.

**Live demo: [it-ops-exam-desk.demo.tanglement.ai](https://it-ops-exam-desk.demo.tanglement.ai)**

The bank, its people, systems and vendors are invented. Nothing is sent to any account or server.

## Try it

Press **Start guided tour**, or:

1. Press **Close the access request**. It is refused and names who still has access.
2. Press **Complete Rosa Imani** and **Complete Theo Brandt**, then close the request again.
3. Press **Test restore of Branch file share**. It fails; fix the job and test again.
4. Read **Report for leadership**.

## What it does

- **Exam requests**: four controls, each tied to a rule over the records. A closed request reopens if its gap returns.
- **Joiners, movers, leavers**: access follows the role, so a mover loses the old role's rights.
- **Patching and restores**: 14 days for a critical patch, a passed restore test every 90 days.
- **Vendors and tickets**: yearly review, a note when a service level is missed, tickets against their time limit.
- **Report**: indicators, open risks and work done, in plain text.

Each visitor gets a separate copy of the data, held in memory.

## Run it

```bash
pip install -e ".[dev]" && PYTHONPATH=src uvicorn exam_desk.api:app --port 8080
pytest
```
