# Is this new staff file safe to load?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://staff-file-load-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-007396?logo=openjdk&logoColor=white)
![Spring Boot](https://img.shields.io/badge/Spring%20Boot-6DB33F?logo=springboot&logoColor=white)
![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)
![MySQL 8](https://img.shields.io/badge/MySQL%208-4479A1?logo=mysql&logoColor=white)

A school district sends a new list of its staff to the system that runs teacher evaluations. This app
checks the list before it is loaded: how many teachers are new, changed or would lose access, which
unfinished evaluations would lose their teacher or evaluator, and whether the load is stopped.

**Live demo: [staff-file-load-check.demo.tanglement.ai](https://staff-file-load-check.demo.tanglement.ai)**

All schools, people and files are made up.

## How it works

1. The file is a [OneRoster 1.1](https://www.imsglobal.org/oneroster-v11-final-csv-tables) CSV bulk set
   (`manifest.csv`, `orgs.csv`, `users.csv`). In a bulk set, a record imported before and now absent is to be
   marked for deletion; here the account is switched off.
2. A check reads only. It compares the file with the accounts in MySQL.
3. More accounts to switch off than the limit: the file is stopped, as with
   [accidental deletions prevention](https://learn.microsoft.com/en-us/entra/identity/app-provisioning/accidental-deletions)
   in Microsoft Entra. The limit of 10 is this demo's choice.
4. A load runs the comparison again under a row lock, in one transaction, and the server refuses a stopped file.

## REST

| Method and path | Does |
|---|---|
| `POST /api/s` | a visitor's own copy of the made-up district |
| `GET /api/s/{id}/preview?file=&limit=` | the comparison; writes nothing |
| `POST /api/s/{id}/load?file=&limit=` | loads, or answers 409 and writes nothing |
| `POST /api/s/{id}/reset` | back to the first visit |
| `GET /api/files/{name}.zip` | the staff file itself |

## Limits

No sign-in, no file upload, teachers and administrators only, and no delta files. The newest 300 visitor
copies are kept. The demo runs as one container with its own MySQL.

## Run

Build the image from this folder with Docker and open port 8080. Tests: `gradle test` with `DB_URL`
pointing at MySQL 8. The made-up files are written by `tools/make_files.py`.
