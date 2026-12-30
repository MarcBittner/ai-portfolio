# An IT desk for one person and a small online shop

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lean-team-it-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When one person runs IT, a leaver's accounts, a phishing click and the monthly report all land on
the same desk. This app works through them on one page.

**Live demo: [lean-team-it-desk.demo.tanglement.ai](https://lean-team-it-desk.demo.tanglement.ai)**

The shop, its people, apps and prices are invented. Nothing is sent to any account system.

## Try it

Press **Start guided tour**, or:

1. Press **Offboard Dev Shah**. Four accounts close, and the shared marketplace login is listed for you.
2. Press **Use sample**, then **Triage ticket**. It becomes a P1, and the card number, email address and password are removed.
3. Under **Access review**, press **Keep** on a flagged account with no reason. It is refused.
4. Read **Monthly report**. It counts what you just did.

## What it does

- **Offboarding**: closes a leaver's accounts in one press; shared logins and apps with no admin API stay open until you say what you did.
- **Help desk**: fixed rules set category, priority (P1 1 h, P2 4 h, P3 24 h, P4 72 h) and first steps. No model is called.
- **Before AI**: card numbers, email addresses and written passwords are taken out before a ticket is saved.
- **Access review**: flags leavers, missing MFA, admin roles with no approval, shared logins and accounts unused for over 60 days.
- **Report**: tickets, security gaps, devices, software spend and AI seats in plain text.

Each visitor gets a separate copy of the data, held in memory.

## Run it

```bash
pip install -e ".[dev]" && PYTHONPATH=src uvicorn it_desk.api:app --port 8080
pytest
```
