# Remote hands work order desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://remote-hands-desk.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A job in a data hall nobody of yours is standing in: checked first, written out exactly, closed only when the report from site matches.

**Live demo: [remote-hands-desk.demo.tanglement.ai](https://remote-hands-desk.demo.tanglement.ai)**

All sites, providers, servers, serial numbers and tickets are made up.

## Try it

1. Press **Failed power supply**: three checks pass and the steps are written.
2. Press **Load a report with a wrong serial**, then **Check the report**: the order stays open and the reply to site is written.
3. Press **Add a GPU node**: blocked, the rack could not run on one feed.
4. Change the agreed response time in the provider scorecard.

## Checks

- Rack units are free.
- The rack still runs on one feed at no more than 80 % of the breaker.
- A spare is on site.
- A live server is only touched for a part that swaps while running.
- The job does not overlap the local trading hours.

## Limits

- No language model is called.
- Nothing is stored; inventory is a fixed example and every visit starts from it.
- Trading days, holidays and time zone changes are not modelled.

## Run it

```
pip install -e '.[dev]'
pytest
uvicorn hands.api:app --port 8080
```
