# Device trust gate desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://device-trust-gate-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company wants to block sign-ins from laptops that are out of date or unencrypted, and fix them. This app decides sign-ins from app assignment and laptop state, and opens a
repair ticket that a named approver signs off.

**Live demo: [device-trust-gate-desk.demo.tanglement.ai](https://device-trust-gate-desk.demo.tanglement.ai)**

The company, people and laptops are invented. No real system is read or changed.

![The fleet after a scan, with sign-in decisions and tickets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-trust-gate-desk/docs/main.webp)

## Try it

1. Press **1. Scan the fleet**. You see 14 raw findings, 11 verified and 3 dropped: two for a laptop whose owner is on leave, one covered by a dated exception. Eight tickets open.
2. Press **2. Check a sign-in (Omar to the ledger)**. The decision reads block, with the failing checks and an explanation. A note says the mode is audit, so it is not yet enforced.
3. Press **3. Fix his laptop (draft and approve)**. A note to Omar is drafted, the IT admin approves with a change record, and the ledger decision becomes allow.
4. Press **4. Simulate turning enforcement on**. You see 8 sign-in pairs blocked, 2 asked for a second step and 25 allowed.
5. Press **5. Intune webhook for a new problem**. A healthy laptop opens no ticket. A laptop that already has an open ticket is reported as a duplicate.

## What it does

| Part | What it does |
|---|---|
| Fleet posture and sign-in decisions | One row per laptop: owner, device manager, scan marks and app decisions |
| What just happened | The result of the step you pressed |
| Remediation tickets | Priority, deadline, device manager action and control id, with draft and approve buttons |
| Evidence | Audit chain status, links to JSON and Terraform, and a scored test against hand-written answers |

Checks cover enrolment, disk encryption, the security sensor, operating system version, patch age and device manager check-in. Top tier apps check all six, the middle tier the first four, and the low tier the first two. A dated exception can waive a check. An unenrolled laptop is checked for enrolment only.

## How the AI is kept honest

- **The model does not decide.** Plain code turns check results into allow, step-up or block, and picks priorities and actions. A configured model writes the explanation and the note. Limit: the explanation is shown without a fact check, so read the listed checks.
- **The note to the employee is checked.** Unless the gateway labels a note offline, code swaps it for a template if it has a listed word for a check not on the ticket. Limit: the word list is short.
- **Some findings are dropped for a stated reason.** Leave excuses patch age and check-in findings. A dated exception excuses its own check until its date, judged against a fixed demo date. Limit: the sign-in gate honours exceptions but not leave.
- **A ticket needs a listed approver.** The name must be one of two approvers, the device owner is refused, and approving a ticket for an owner with a financial reporting app needs a change reference. Limit: there is no login, so anyone calling the API can send an approver's name.
- **The audit log is hash chained.** Each entry stores a hash covering the one before, so changing its text without new hashes breaks the check. Limit: dropping the last entries, or recomputing hashes, can pass.

![The explanation and the repair ticket for one laptop](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-trust-gate-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Checks and decision]
  A --> T[Tickets, approval, audit chain]
  C --> D[(Invented tenant in memory)]
  T --> D
  A -.explanation and note.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI with Pydantic, run by Uvicorn |
| Page | One HTML file with its script inline |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/device-trust-gate-desk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8071. Set `LLM_GATEWAY_URL` to use a model through a gateway that needs no key and no model name. Otherwise templates answer.

## Technical details

- **State:** in memory, with no database. The page sends a random id in an `x-session` header to pick its copy.
- **Evidence links:** the plain links to the evidence bundle and audit log send no session header. They show the shared default session, not what you did on the page.
- **Privacy:** with a gateway set, each model request carries a visitor id taken from `X-Forwarded-For` or your address.
- **Webhook:** `POST /api/webhooks/intune` answers a noncompliant event with duplicate while a ticket for that device is open.
- **Terraform:** `GET /api/policy.tf` renders two Okta device assurance resources (minimum OS version and disk encryption) and two sign-on rules. It is text only, refers to a policy it does not define, and was not applied or validated.
- **Scored test:** the expected answers are written by hand. With the second pass precision is 1.0; without it, 0.786.
- **Not included:** real Jamf, Intune or Okta links, or login.
