# Tech fold-in desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tech-foldin-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that buys smaller businesses inherits their software, phone, hosting and IT support
contracts. Each one renews on its own date with its own notice period, and a missed date costs
another year. This app shows which to move onto the company's own systems, by when, what it does
to this year's operating and capital budget, and which moves are unsafe.

**Live demo: [tech-foldin-desk-demo.tanglement.dev](https://tech-foldin-desk-demo.tanglement.dev)**

Every company, vendor, price and date in it is made up.

## Try it

Press **Guided tour**, or:

1. Under **3**, press **Move to ours** on a contract. The forecast under **2** changes.
2. Set its move date after the contract ends, or in the busy month. It is blocked with the reason.
3. Add the second business under **1**, then copy the report under **4**.

## How it decides

- The last day to give notice is the renewal date less the notice period. Once it has passed, the contract runs another year.
- A move saves the old contract's cost from its end date and adds our per-person cost from the move date, within the calendar year. One-time moving cost counts as capital spend.
- No move after the old contract ends, in the past, or in a freeze window. Two moves in one week are listed as a risk.

It keeps no data on the server; choices live in the open page.

## Run it

```sh
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8062
./run.sh test
```
