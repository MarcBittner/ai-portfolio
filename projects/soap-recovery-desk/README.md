# SOAP recovery desk for a health data exchange

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://soap-recovery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

For the person who keeps old SOAP services and their databases running while they move to a new
platform. A clinic's requests are being refused. The desk shows which security check failed, tries
to restore a backup, tracks overdue security fixes, and shows what still blocks the move.

**Live demo: [soap-recovery-desk-demo.tanglement.dev](https://soap-recovery-desk-demo.tanglement.dev)**

All clinics, members, certificates and finding ids are invented.

![The 3 AM call screen with a refused SOAP request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soap-recovery-desk/docs/main.webp)

## Try it

Press **Reset sample data** first, because visitors share one estate.

1. On **3 AM call**, press **Send request**. The reply is a wsse:FailedCheck fault: the certificate has expired. **Draft on-call note** writes a short handover.
2. Press **1. Generate new certificate**, then **3. Sign with new certificate**, then **Send request**. It is refused again, because the server does not trust the new certificate. Press **2. Import into server truststore** and send again: 200 OK.
3. On **Restore test**, press **Run backup**, which exits 0. Press **Test restore**, which fails: the message_log table comes back empty. Press **Remove the exclude line**.
4. On **STIG and IAVM**, press **Fix** on EX-DB-01 and on IAVM-EX-101, the two overdue items.
5. On **Migration**, press **Compare 200 members**, then **Fix the member id mapping**, then compare again. Go back to **Restore test** and press **Run backup** and **Test restore**. On **Migration**, press the cut over button. It only marks the service as cut over.

## Screens

| Screen | What it does |
|---|---|
| 3 AM call | Sends a signed SOAP request and lists the server's checks |
| Restore test | Takes a backup, restores it into an empty database and compares |
| STIG and IAVM | Findings with due dates, fixes and collected evidence |
| Migration | Compares old and new replies, holds the cut over button and the change history |

Four boxes at the top show the cut over gates.

## Why it is built this way

- **A backup counts only after a restore test.** It does not check roles or server settings.
- **The server checks each message itself.** It checks that the certificate is trusted and in date, that the message has not expired, and that both digests and the RSA signature match. The sender sets the expiry, with no upper limit. This is one signing profile, not all of WS-Security.
- **Database evidence is read from the running server.** It records the output of `SHOW`, a time and a short hash. Operating system patches are simulated and labelled.
- **A model may word the note, inside limits.** A draft with digits found nowhere in the facts, or a plain word such as skip or disable, is replaced by a plain note. Other wrong sentences get through, so read it against the checks.

![The restore test failing on the empty message_log table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soap-recovery-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  C[SOAP client] -->|/soap/eligibility| A
  A --> W[WS-Security check]
  W --> T[PKCS#12 truststore]
  A --> P[(PostgreSQL)]
  A -->|pg_dump| F[Backup file]
  F -->|pg_restore| S[(Empty scratch database)]
  A -.->|facts of the failure| M[Language model gateway]
```

## Stack

| Part | Used here |
|---|---|
| Server | Python, FastAPI, uvicorn |
| Database | PostgreSQL with `pg_dump` and `pg_restore` |
| SOAP security | `lxml` for XML, `cryptography` for X.509, RSA and PKCS#12 |
| Page | One static HTML file |

## Run it

Needs Python 3.11 or later and a throwaway PostgreSQL server with its `pg_dump` and `pg_restore` tools. The database user must be able to create databases and change system settings. The app drops and rebuilds its tables in that database.

```bash
pip install -e ".[dev]"
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
python -m soapdesk
```

Then open http://localhost:8080. Run `pytest` with the same `DATABASE_URL` set.

## Technical details

- The container image carries its own PostgreSQL. `start.sh` copies a fresh cluster at each start unless `DATABASE_URL` is set.
- There is one sample estate. Visitors share its certificates, backups and findings.
- `POST /soap/eligibility` accepts a signed envelope. The request under **SOAP request and reply** can be replayed there until it expires or the sample data is reset.
- The note is the one call to a model. `LLM_GATEWAY_URL` names an OpenAI-style endpoint. Leave it empty and code writes the note. The facts sent hold no member data.
- Evidence of a pass older than 30 days is marked out of date.
- Not included: message encryption, replay protection, certificate revocation, Oracle databases, real patching and a real new platform. The new platform is a function in `desk.py`.
- Tests refuse an altered body and a stale message, and cover the note filter and the guided path on a real PostgreSQL.
