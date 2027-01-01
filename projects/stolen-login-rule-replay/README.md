# Which rule would have stopped the stolen login

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stolen-login-rule-replay-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A thief used a colleague's login for 195 minutes. A security director now has to decide which one rule to sign, and whether the outside security partner kept its contract. This page replays the evening with one rule in force and shows the minute it would have ended, and who let the time pass.

**Live demo: [stolen-login-rule-replay-demo.tanglement.dev](https://stolen-login-rule-replay-demo.tanglement.dev)**

The nonprofit, its people, the partner, the contract, the logs and all figures are made up.

![The evening replayed with one rule in force](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stolen-login-rule-replay/docs/screenshot.png)

## Try it

1. Press **Replay that evening**. As it was: the thief is inside 195 minutes and opens 64 client files. The partner kept 2 of 3 times, and 134 minutes passed.
2. Choose **Tie the session to the device**. Nothing moves. The rule covers desktop and phone programs, and the thief used a browser.
3. Choose **Lock the account when its risk turns high**. Mail closes between 17:31 and 17:46. Files stay open until 18:19. The thief is inside 75 minutes and opens 39 to 41 files.
4. Choose **A key that false pages cannot use**. The thief never gets in, and the later events turn grey.
5. Press **Print this page for the month** to get the decision, the partner's three times and one question for the quarterly review.

**Take the tour** walks through the same in four stops. **Reset sample data** returns to the first view.

## What it does

| Part | What it does |
|---|---|
| Answer | Two sentences, minutes inside and client files opened |
| Line of time | Each stretch with its owner, then each event; what the rule prevents turns grey |
| Three questions | Does the rule cover this, at which point does it act, was its signal there |
| Partner | Three contract times, judged with the duty list and time zones of the day |
| Practice incidents | 24 made-up incidents under the chosen rule |
| Policy file | Each rule as a report-only access policy in Microsoft Graph format |

## Who runs it this way

The rules follow public documentation. This is our own code reading it, not a vendor's service.

- Token protection covers [desktop and phone programs](https://learn.microsoft.com/en-us/entra/identity/conditional-access/concept-token-protection); browsers only in a [preview for some Azure pages](https://learn.microsoft.com/en-us/entra/identity/conditional-access/deployment-guide-token-protection-web-apps).
- A running session reacts to events with [up to 15 minutes delay](https://learn.microsoft.com/en-us/entra/identity/conditional-access/concept-continuous-access-evaluation); for [high user risk, SharePoint does not](https://learn.microsoft.com/en-us/security/zero-trust/zero-trust-continuous-access-evaluation-microsoft-365).
- Some risks are [found only afterwards](https://learn.microsoft.com/en-us/entra/id-protection/concept-identity-protection-risks); the remedy [does not cover guests](https://learn.microsoft.com/en-us/entra/id-protection/concept-identity-protection-policies).
- Access tokens [live 60 to 90 minutes](https://learn.microsoft.com/en-us/entra/identity-platform/access-tokens) by default.
- Phishing resistance is [defined by NIST](https://pages.nist.gov/800-63-4/sp800-63b.html) and required through an [authentication strength](https://learn.microsoft.com/en-us/entra/identity/authentication/concept-authentication-strengths). The [attack is catalogued](https://attack.mitre.org/techniques/T1539/).
- Emergency accounts should be [tested at least every 90 days](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

## Why it is built this way

- **Only what was known that minute counts.** The sign-in row carries a high risk that was written back later. The code uses the time of detection, and a test forbids the other reading.
- **A rule must be required, and must reach the thing used.** The code reads the policy file. A policy that still accepts a phone prompt stops nothing.
- **Uncertainty stays visible.** Where the delay is a range, the page shows both ends and counts files for both. Where a field is missing, the answer is "the record does not say".
- **The partner is judged on the contract.** Its log says handed over after 3 minutes. It was a mail to somebody off duty. An old duty list that we sent would make the miss ours.
- **One evening is not enough.** The same code runs 24 incidents whose answers were written by hand first, by the same author. The page counts both kinds of mistake.

![The three questions and the partner's times](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stolen-login-rule-replay/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[One HTML page] --> A[FastAPI]
  A --> E[evening.py: counts from the record]
  E --> J[judge.py: rule verdicts]
  E --> H[handover.py: duty list and zones]
  J --> P[(policy JSON)]
  E --> R[(record and incidents JSON)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | JSON files, zoneinfo for time zones |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/stolen-login-rule-replay
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn loginrules.app:app --port 8080
```

## Technical details

- **Privacy and limits:** no sign-in, no database, nothing a visitor sends is kept; the only input is one of five fixed choices.
- **Data:** the logs use column names of the Microsoft sign-in log tables, joined by session id.
- **Tests:** 96 verdicts and 8 trap hand-overs against hand-written answers, the evening's figures, and the failure cases.
- **Assumptions:** files are in SharePoint, devices run Windows, and the contract times are our own example.
- **Left out:** detection rules, live alerts, revoking, lock-out preview, several rules at once, credits, legal advice on telling clients.
- **Policy files:** not loaded into a real tenant. The device-tying control is in the beta endpoint only, and the file says so.
- **Main choice:** our own rule reading over calls to a real account, which this demo does not have.
- **Ten times the size:** read logs and cases from their source systems and judge one session at a time.
- **People's data:** here there is none. Real staff logs from the US, UK, Australia and Canada fall under each country's privacy law, including where they are stored.
