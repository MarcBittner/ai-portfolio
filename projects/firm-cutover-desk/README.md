# Firm cutover desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://firm-cutover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A newly acquired accounting firm has to move onto the shared systems without disrupting client
work. The person running the integration needs to know whether it can move on a given weekend,
what is still open, who owns each item, and what to tell leadership.

**Live demo: [firm-cutover-desk.demo.tanglement.ai](https://firm-cutover-desk.demo.tanglement.ai)**

The firm, its people, files and dates are invented. Nothing connects to a real system.

## Try it

Press **Start the tour**, then **Do this step** six times. Or by hand:

1. Set **Cutover date** to 10 September 2027. It is refused as part of the extension deadlines.
2. Open **Data check**. 137 business files are missing and 6 extra people can open audit papers.
3. Open **Roadmap** and make **Devices** 15 days late. The finish and the first safe Friday move.
4. Close all four open items on **Go / no-go**, and pick the first safe Friday. The answer is GO.
5. Open **Leader report** and copy the note.

## Why it is built this way

- **A date is refused with a reason.** Filing seasons (15 January to 18 April, 1 September to 18
  October) are blocked, and so is a date before the work ends or a day other than Friday. The
  season limits are this demo's assumption, not a tax rule.
- **The longest chain is computed.** A late task moves the date only when it reaches that chain.
- **Counts and access are compared separately.** Every file can arrive and the wrong people can
  still open it. Counts do not prove that file contents match.
- **The server keeps nothing.** The browser sends its choices with each request.

## Run it

```sh
./run.sh            # http://localhost:8080
.venv/bin/pytest
```
