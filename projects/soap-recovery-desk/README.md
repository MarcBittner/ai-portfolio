# SOAP recovery desk for a health data exchange

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://soap-recovery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

For the person who keeps old SOAP services and their databases running while they are moved to a new
platform. It is 3 AM and a clinic's requests are being refused. The desk shows why, proves the
database can be restored, tracks the security fixes, and says whether the service is ready to move.

**Live demo: [soap-recovery-desk-demo.tanglement.dev](https://soap-recovery-desk-demo.tanglement.dev)**

All clinics, members, certificates and finding ids are invented.

![A SOAP request refused because the clinic's certificate has expired](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soap-recovery-desk/docs/call.webp)

## Try it

1. On **3 AM call**, press **Send request**. The reply is `wsse:FailedCheck`: the certificate has expired. **Draft on-call note** writes a handover.
2. Press **1. Generate new certificate**, then **3. Sign with new certificate**, then **Send request**. It is refused again, because the server does not trust the new certificate yet. Press **2. Import into server truststore** and send again: `200 OK`.
3. On **Restore test**, press **Run backup**, which reports success. Press **Test restore**, which fails: the `message_log` table comes back empty. Press **Remove the exclude line**.
4. On **STIG and IAVM**, press **Fix** on `EX-DB-01` and on `IAVM-EX-101`, the two overdue items.
5. On **Migration**, press **Compare 200 members**, **Fix the member id mapping**, then compare again. Go back to **Restore test** and press **Run backup** and **Test restore**. On **Migration**, press **Cut over Eligibility lookup**.

## Screens

| Screen | What it does |
|---|---|
| 3 AM call | Sends a signed SOAP request and lists the server's checks in order |
| Restore test | Takes a backup, restores it into an empty database and compares |
| STIG and IAVM | Findings with due dates, fixes and collected evidence |
| Migration | Compares legacy and new replies, holds the cut over gates, shows the change history |

The four boxes at the top are the gates. **Reset sample data** starts over.

## Why it is built this way

- **A backup counts after it has been restored.** The test loads the dump into an empty database, compares row counts and checksums for three tables and runs the eligibility query. It checks data in those tables, not roles or server settings.
- **A change makes the last restore test stale.** Fixes, certificate changes and mapping changes move a change counter, and the restore gate compares against it. Changes made outside the app are not seen.
- **The server decides on the signature, not the screen.** Each request is checked for trust, validity dates, timestamp, digests and RSA signature. This covers one signing profile, not all of WS-Security.
- **Evidence is read from the system.** Database findings record the output of `SHOW`, a time and a hash. Operating system patches are simulated and labelled.
- **Code finds the cause, a model words the note.** A draft with a number that is not in the facts, or that suggests skipping a check, is replaced by a plain note. It cannot catch every wrong sentence.

![A backup that reported success and failed its restore test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soap-recovery-desk/docs/restore.webp)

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
  A -.->|facts only| M[Language model gateway]
```

## Stack

| Part | Used here |
|---|---|
| Server | Python, FastAPI, uvicorn |
| Database | PostgreSQL with `pg_dump` and `pg_restore` |
| SOAP security | `lxml` for XML, `cryptography` for X.509, RSA and PKCS#12 |
| Page | One static HTML file |

## Run it

Needs Docker.

```bash
docker build -t soap-recovery-desk .
docker run --rm -p 8080:8080 soap-recovery-desk
```

Then open `http://localhost:8080`. `label=local sh ci.sh` runs the lint and tests inside the image.

## Technical details

- The database runs inside the container and is rebuilt at start. Set `DATABASE_URL` to use another server; it needs the right to create databases and change system settings, so use a throwaway one.
- There is one shared sample estate. Two visitors at once see each other's actions.
- `POST /soap/eligibility` accepts a signed envelope. The request shown under **SOAP request and reply** can be replayed there until its timestamp expires.
- The note is the one call to a model. `LLM_GATEWAY_URL` names an OpenAI-style endpoint; leave it empty and code writes the note. The facts sent hold no member data.
- Not included: message encryption, replay protection, certificate revocation, Oracle databases, real patching and a real new platform. The new platform is a function in `desk.py`.
- Tests cover the signature checks, the note filter and the whole guided path against a real PostgreSQL.
