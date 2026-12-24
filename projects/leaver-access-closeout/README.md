# leaver-access-closeout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://leaver-access-closeout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone has left and their single sign-on is off. Their access is not gone: apps with their own passwords, open sessions, access tokens and shared passwords still work. This demo is the offboarding ticket for the IT admin who has to close each of those and show an auditor the proof.

**Live demo: [leaver-access-closeout-demo.tanglement.dev](https://leaver-access-closeout-demo.tanglement.dev)**

The employee, the apps and the records are invented.

![The ticket after the first run: two accounts still need a decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leaver-access-closeout/docs/screenshot.png)

## Try it

1. Press **Run offboarding**. Five accounts turn to **Verified removed**. The two that need you move to the top: **Social publishing** shows **Needs new owner** and **Cloud console** shows **Timed out**.
2. In the **Social publishing** row, keep **Content lead** in the list and press **Transfer and remove**. Ownership moves first, then the login is removed and the app is read again.
3. In the **Cloud console** row, press **Retry and read back**. This time the app answers, and the access key is removed.
4. Under **Shared secrets they could read**, press **Rotate 3 shared secrets**. The headline changes to **Access closed out. Ready to close the ticket.**
5. Press **Close ticket**. Two follow-ups with due dates appear: the laptop that is not back, and the token used after the last day. **Download evidence CSV** saves the record.

Pressing **Close ticket** earlier is refused, with a list of what is still open. **Reset sample data** starts over.

## What it does

| Part of the page | What it does |
|---|---|
| Accounts | Shows what still works in each app, and removes it |
| Shared secrets they could read | Changes the shared passwords and keys once the vault login is gone |
| Laptop | Shows the lock, and checks the laptop in against its asset tag |
| Open follow-ups | Work that may outlive the ticket, each with a due date |
| Audit evidence | Time, step, result and proof, also as a CSV file |

## Why it is built this way

- **Removed means read again and found empty.** An app that answers "OK" is not proof. On the code host the second read finds a token that outlived the member, and it is revoked. Limit: the read sees only what the app reports.
- **A timeout means unknown.** Unknown blocks the close, and the retry reads the account before it changes it. Limit: a person has to press retry.
- **The only owner is replaced before removal.** Otherwise the brand accounts would be left without an owner. Limit: this demo models one app with an owner.
- **The vault goes before the shared secrets.** Otherwise the person could read the new values. Limit: a rotated secret is recorded, not tested against the system that uses it.

![The audit evidence after the ticket is closed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leaver-access-closeout/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| A[FastAPI routes]
  A --> R[Offboarding rules]
  R -->|read, remove, read again| S[Stand-in apps]
  R --> E[Evidence rows]
  E -->|CSV| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its script inside, no build step |
| Tests | pytest |

## Run it

Needs Docker. The page is then at http://localhost:8080.

```bash
docker build -t leaver-access-closeout .
docker run --rm -p 8080:8080 leaver-access-closeout
```

Without Docker, in a Python 3.11 virtual environment:

```bash
pip install -e ".[dev]"
python -m closeout
```

The checks:

```bash
python -m ruff check src tests
pytest -q
```

## Technical details

- **Code:** `engine.py` holds the rules, `apps.py` the stand-in apps with their own state, and `api.py` the routes, listed at `/docs`.
- **Answers:** a refused step gives 409 or 422. An app that timed out gives 424.
- **Visitors:** one cookie gives each browser its own ticket. The server keeps the 500 used most recently, in memory only. After a restart the page says that the ticket was started again.
- **Tests cover:** the second read, the leftover token, the only owner, the timeout and retry, the rotation order, the refused close, the laptop lock, separate visitors and a restart.
- **Not included:** connections to real products, finding accounts that are not on the ticket, sign-in for the admin, more than one leaver, and onboarding. No language model is used.
