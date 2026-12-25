# Tax release readiness desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tax-release-readiness-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A quality lead for government tax billing has to say whether a release can ship, and show why.
This desk ties promises to a client to tests, holds the release while a promise is unproven and not excepted,
and lets an escaped defect become a test.

**Live demo: [tax-release-readiness-desk.demo.tanglement.ai](https://tax-release-readiness-desk.demo.tanglement.ai)**

The county, the people and the figures are invented.

![The release decision with the list of obligations](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tax-release-readiness-desk/docs/main.webp)

## Try it

1. Open the page. It says Hold and lists five obligations that failed or have no test. On the early-payment discount row, press **Evidence**. The case paid Nov 30, 2026 expected 4345.34 and got 4390.61.
2. Press **Load fixed build 2026.11.1**. The discount, payment posting and help assistant rows turn met. Two rows with no test still hold the release.
3. In the table of escaped defects, press **Add regression test**. The lien sale row turns met.
4. Under Request an exception, press **Submit for approval** without changing anything. It is refused, because the approver is also the owner.
5. Change **Approver** to another name, such as "Sam, client services director", and press **Submit for approval** again. The page says Go with exception and shows who approved it and the follow-up date.

**Start over** puts the release back to Hold.

## What it does

The demo is one page. The top shows the decision and what blocks it.

| Part | What it does |
|---|---|
| What we owe the client, and the proof | Six obligations, each with its tier and status. **Evidence** opens the test cases where a test exists |
| Request an exception | Asks for an obligation, owner, approver, follow-up date and reason |
| Learning from what reached clients | Shows an escaped defect, its root cause and a button that adds its test |
| Quality measures | Shows test coverage, defects from four past releases and open actions |

## Why it is built this way

- **Met or failed comes from running the billing code, not from a ticked box.** The limit: the replies of the help assistant are recorded text, so no model runs, and their deadline is compared with a date written into the check.
- **A missing test holds the release, like a failed one.** The limit: a tier 2 obligation can be released through an exception.
- **The server refuses an exception for a tier 1 obligation.** These protect money and property, so they must be met. The limit: the tiers are written into the code by hand.
- **The approver's name must differ from the owner's.** Capitals and outer spaces are ignored. The limit: it compares text, so the same person written another way passes.

![A go decision with one approved exception](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tax-release-readiness-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One page] -->|build, added tests, exceptions| A[FastAPI]
  A --> G[Release gate and exception rules]
  G --> C[Checks]
  C --> B[Billing code under test]
  G -->|decision and evidence| P
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and Pydantic |
| Front end | One page of plain HTML with its own script |
| Data | Written into the code, with no database |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. Run from the project folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
python -m readiness
```

Then open port 8080 on your own machine.

## Technical details

- **State:** the page holds your choices and sends them with each request. The server keeps none of them, so one visitor does not change what another sees.
- **Privacy:** there is no sign-in. The server does not store the names typed in the form.
- **Billing code:** bills, discount windows, payment posting and the lien list. Two builds exist. The first carries planted defects in the discount window and in payment retries.
- **Help assistant check:** it compares the reply's dollar figure with what billing computes, and a date written as "until Month day, year" with a fixed last day. It is a text match, so other wordings can slip past.
- **Tests:** they cover the held release, the discount edge, the path to a go decision, refused exceptions and the reply check.
- **Not included:** stored history, real assistant calls and a load test, which the page shows as a gap. Past release figures are invented.
