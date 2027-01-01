# Is this AI agent really the supplier's?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://supplier-agent-identity-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![A2A SDK](https://img.shields.io/badge/A2A-SDK-555555)
![MCP](https://img.shields.io/badge/MCP-tool-555555)

A bakery's ordering program is about to send an order to a supplier's program. Is it really the supplier's?
This page runs four checks first, and says why an order stopped.

**Live demo: [supplier-agent-identity-check-demo.tanglement.dev](https://supplier-agent-identity-check-demo.tanglement.dev)**

The firms, certificate authorities and order are made up. All their names end in `.example`.

![An order refused at check 3, with no order received by the other agent](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supplier-agent-identity-check/docs/screenshot.png)

## Try it

1. Leave **Break one thing:** on **Nothing** and press **Check, then send the order**. You read **Order sent: all four checks passed** and **Orders received by the other agent: 1**.
2. Choose **Someone else got a trusted ID card for this name (try this)** and press the button again. It says **Refused at check 3**, and 0 orders arrived. An ordinary secure connection would have sent it.
3. Under check 3, open **For the engineer**. It shows the signed fingerprint and the certificate on the line.
4. Open **96 meetings** to see what got through, what was stopped, and how a certificate check alone did.

**Show me in 4 steps** walks this path. **Reset sample data** starts over.

## What it does

| Check, in the page's words | What runs |
|---|---|
| The address book entry is genuine | Unbound validates the supplier's SVCB, A and TLSA records with DNSSEC |
| The ID card is valid | Python's `ssl` module checks chain, name and dates at a TLS 1.3 handshake |
| It is the ID card the supplier announced | SHA-256 of the certificate or its key against the TLSA record |
| Its description is unchanged, and it accepts us | The A2A agent card against the digest in DNS, then our certificate checked by the supplier |

Also `POST /api/check` and the MCP tool `check_supplier_agent` at `/mcp`.

## Why it is built this way

- **One connection.** The certificate is read from the socket that carries the order. A test shows that a two-connection client can be handed to another certificate.
- **Unsigned is not an attack.** Bogus DNSSEC is refused. Insecure and indeterminate read "cannot be proven", and a person decides.
- **Both certificate checks run.** The ordinary check accepts a second certificate from any trusted authority. A TLSA record with usage 3 alone ignores names and dates.
- **A refused buyer shows at the first read.** In TLS 1.3 the handshake looks fine. Check 4 shows the failed read and the supplier's log.
- **Answers came first.** `data/meetings.json` was committed before the checker, which cannot read it. A test holds that.

![Check 3 open, comparing the signed fingerprint with the certificate on the line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supplier-agent-identity-check/docs/detail.png)

## Who runs it this way

- The DNS-AID reference library, opened as a package from https://pypi.org/project/dns-aid/ (version 0.28.1). It publishes agents as SVCB records with a card digest in `key65401`, and refuses a card that does not match. It can also compare TLSA records. It treats DNSSEC and DANE as recommended. This demo requires both.
- DNSSEC answers: https://www.rfc-editor.org/rfc/rfc4035 (4.3). TLSA use: https://www.rfc-editor.org/rfc/rfc6698 (4.1). Names, dates and renewal: https://www.rfc-editor.org/rfc/rfc7671 (5.1, 8.1). Error codes: https://www.rfc-editor.org/rfc/rfc8914.
- Related Internet-Drafts: https://datatracker.ietf.org/doc/draft-mozleywilliams-dnsop-dnsaid/ and https://datatracker.ietf.org/doc/draft-narajala-courtney-ansv2/. The records follow DNS-AID forms; the Agent Name Service is not implemented.

## Architecture

```mermaid
flowchart LR
  P[Page or MCP tool] --> A[FastAPI]
  A --> C[checker.py]
  C --> U[Unbound]
  U --> D[Signed zones, dnspython server]
  C -->|one mutual TLS connection| S[Supplier agent]
  K[world.py: keys and certificates] --> D
  K --> S
```

Each check builds its own zones, resolver and supplier, so visitors cannot affect each other.

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file, plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, MCP SDK |
| DNS | Unbound to validate, dnspython to sign and serve |
| Certificates and TLS | `cryptography`, Python `ssl` |
| Agent messages | A2A SDK types |
| Tests | pytest, ruff, `openssl verify` and dnspython as second opinions |

## Run it

Needs Python 3.11+, `openssl` and Unbound.

```bash
cd projects/supplier-agent-identity-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m agentcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** a visitor sends one of eight words. No address, domain, file or text of their own is accepted or kept.
- **Limits:** four checks at a time, 5 seconds each. A fifth waits, then gets a "busy" answer.
- **Data:** keys and certificates are renewed every 12 hours. None is in the repository.
- **Tests:** each fault and DNSSEC answer, a renewal, the 96 meetings, `openssl` and dnspython agreement.
- **A2A:** the SDK builds and reads the card and message. The request is sent by this code, because the SDK's client opens its own connection.
- **Assumption:** the buyer trusts two test authorities.
- **Left out:** a public log, withdrawal lists, signed cards, real domains and any AI model, since none is needed to decide.
- **Main choice:** check and send on one socket. Not taken: a separate verification service, which cannot vouch for the caller's connection.
- **At ten times the size:** a long-lived resolver with a cache instead of one per check, and connections that are checked once and reused.
- **Personal data:** none is collected or held.
