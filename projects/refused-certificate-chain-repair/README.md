# Why is this server certificate refused?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://refused-certificate-chain-repair.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A server shows a certificate, its ID card, and the other side says no. This page is for the person who has to
fix that. It draws the chain of signatures, marks the broken link and gives the command that repairs it.

**Live demo: [refused-certificate-chain-repair.demo.tanglement.ai](https://refused-certificate-chain-repair.demo.tanglement.ai)**

The sample certificates, authorities and server names are made up. They are real certificate files, made with `openssl`.

![A chain with the missing middle certificate marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/refused-certificate-chain-repair/docs/screenshot.png)

## Try it

1. Leave **Sample: no middle certificate** selected and press **Check the chain**. The chain is drawn from server to root, with a red box where `Example Issuing CA` is missing. `openssl` reports error 20.
2. Press **Apply the repair and check again**. The same check runs with the middle certificate sent along, and the page reads **Passes**.
3. Choose **Sample: wrong server name** and press **Check the chain**. The repair lists the commands for a new request, with `openssl` and with `certreq`.
4. Choose **My own: paste certificates**, press **Fill the box with made-up certificates**, then **Check the chain**. Error 19 says the private root is not trusted. Press **Trust this root and check again**.

## What it does

| Part | What it does |
|---|---|
| Samples | Five faults: middle certificate missing, run out, wrong name, not allowed for servers, withdrawn |
| Paste box | Checks your public certificates against the operating system's public roots, and a CRL if you paste one |
| Chain | Server to root, with the link `openssl` stopped at marked |
| Message | What `openssl` printed, the command that ran, and one plain sentence |
| Repair | Commands for `openssl` and for Microsoft's certificate service (AD CS) |
| 4-step tour, Reset sample data | Walks through the first sample, or brings back the first visit |

## Why it is built this way

- **The verdict is openssl's.** The server runs `openssl verify` as an argument list, without a shell, and shows its output and command.
- **A repair is proved by the same check.** For a sample, the replacement file was issued by the same made-up authority when the image was built. Applying it runs the same command again.
- **A private key is turned away.** The page does not send a text that mentions one, and the server refuses such a request before parsing or storing anything.
- **Pasted text cannot write a command.** Blocks are parsed and written back to a temporary folder that is deleted after the answer. Only names made of ordinary host name characters appear in repair commands.
- **It says what it did not check.** Without a CRL it says withdrawal was not checked, and without a server name it says the name was not checked.

![A wrong server name with its repair commands](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/refused-certificate-chain-repair/docs/detail.png)

## Who runs it this way

The check is the `openssl verify` command, documented at https://docs.openssl.org/3.0/man1/openssl-verify/. The rules for following a chain are in RFC 5280, section 6: https://www.rfc-editor.org/rfc/rfc5280. Matching the server name is an extra check by `openssl`, outside that section.

The Microsoft commands follow https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/certreq_1, https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/certutil and, for the `[EnhancedKeyUsageExtension]` section, https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/enable-ldap-over-ssl-3rd-certification-authority. They are shown as text and were not run.

## Architecture

```mermaid
flowchart LR
  B[Static page] -->|sample id or PEM text| A[FastAPI]
  G[make_sets.py at image build] --> S[(Five sample sets)]
  S --> C[check.py]
  A --> C
  C -->|argument list| O[openssl verify]
  C --> R[repairs.py: sentence and commands]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML file with plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Check | The `openssl` program |
| Drawing | cryptography reads the certificates |
| Data | Files only, no database |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim-bookworm` |

## Run it

Needs Linux, Python 3.11 or newer, `openssl`, and public roots at `/etc/ssl/certs/ca-certificates.crt` (Debian or Ubuntu).

```bash
cd projects/refused-certificate-chain-repair
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m certrepair
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in and no database. Pasted certificates live in a temporary folder for one request. The server's access log holds the caller's address, path and status, not the text.
- **Limits:** 60,000 characters, 10 certificates, 2 CRLs, 10 seconds for `openssl`, four checks at once.
- **Data:** the samples are made at image build, and their private keys are deleted then. Their certificates expire about five years after the build.
- **Tests:** each fault fails with its `openssl` error number and passes after the repair. Private keys, odd server names and hostile certificate names are covered.
- **Assumption:** the certificate is a server's. The client side of mutual TLS is not checked.
- **One fault at a time:** `openssl` stops at the first problem. Repair it and check again.
- **Left out:** scanning, other servers, estate lists, post-quantum planning and a language model: one job only.
- **Main choice:** run the `openssl` program. Not taken: path checking written in Python, which would be an imitation of what an administrator runs.
- **At ten times the use:** run more containers, as nothing is stored.
- **Personal data:** a certificate can hold a person's name or email address. It is processed on the server running the container and not kept. Whoever runs it still answers for that processing under laws such as the GDPR.
