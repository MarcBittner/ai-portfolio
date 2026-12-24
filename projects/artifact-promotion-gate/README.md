# Checking a software release before it reaches customers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://artifact-promotion-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![cryptography](https://img.shields.io/badge/cryptography-3776AB?logo=python&logoColor=white)](https://cryptography.io/)

Before new software goes out, someone should check where it was built, what is inside it and which
known flaws matter. This demo does those checks on sample releases, then says whether each one can
be promoted or is blocked, and why.

**Live demo: [artifact-promotion-gate.demo.tanglement.ai](https://artifact-promotion-gate.demo.tanglement.ai)**

The releases, packages and security advisories are invented.

![A blocked release with its release controls and findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/artifact-promotion-gate/docs/main.webp)

## Try it

1. The page opens on `telemetry-relay`, which is blocked. On the critical finding press **Draft statement from the note**, then **Publish as AppSec** (the application security role).
2. On the high finding press **Request exception**, then **Approve as the developer**, which is refused.
3. Press **Approve as AppSec**. If you published a not affected statement in step 1, the release changes to PROMOTE.
4. Press **Jump 31 days**. The exception has run out and the release is blocked again.
5. Open `ground-console` and `sensor-fusion` to see failed release controls, then press **Show signed decision record**.

## What it does

| Part | What it does |
|---|---|
| Release control | Checks signature, builder, branch, signed bill of materials, package source and license |
| Vulnerabilities from the bill of materials | Matches package versions to advisories and says what to do |
| Program view | Counts releases that can promote, open findings, late findings, active exceptions and releases passing each control |
| Evidence | Shows the signed decision record or the CycloneDX bill of materials |
| Audit log | Lists recent statements and exceptions from your page session |

## Why it is built this way

The verdict comes from code. A model is optional and only drafts a statement about a finding for a person to publish.

- **Exceptions cover findings, not release controls.** A failed control keeps the release blocked. The limit: the roles are buttons with no sign-in.
- **Each approved exception has an end date.** It needs a control written down, a day limit set by severity and approval by the application security role. The limit: approving again restarts the period with no new request, names are plain text, and nothing checks that the control exists.
- **A model draft is checked against the note.** A "not affected" draft is thrown away if the note matches a phrase that says the code is reachable. The limit: the list is short, and "attackers reach it" gets through.
- **A person publishes the statement.** Drafting does not change the verdict. The limit: the server accepts a statement sent without any draft.

![A laptop build blocked by failed release controls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/artifact-promotion-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> G[Gate rules]
  R[Sample releases] --> G
  G --> S[Signed statements]
  A --> D[Draft writer]
  D -->|optional| M[Model gateway]
  D --> K[Keyword rules]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Signing | cryptography, ECDSA P-256 |
| Page | One static HTML file with its own script |
| Model | Optional gateway, set by `LLM_GATEWAY_URL` |
| Storage | No database; visitor state is kept in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/artifact-promotion-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn promotion_gate.api:app --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Blocking:** open critical and high findings block a release. Medium findings do not.
- **Deadlines:** 7, 30 and 90 days for critical, high and medium. A request asks for at most 14, 30 and 90 days, counted from the day of approval. The API can also move the demo clock back.
- **Signing:** provenance and the bill of materials are in-toto statements in DSSE envelopes, bound to the artifact's sha256. The decision record is signed the same way.
- **Signing limits:** the key is made when the app starts and no endpoint hands out the public half. The app builds and signs the sample artifacts itself. This is not Sigstore.
- **State:** each page load gets its own session. The server keeps up to 200 sessions, and a restart clears them.
- **Privacy:** when a gateway is set, a draft request sends the advisory title, your note and the first forwarded address, if any.
- **Model replies:** an unset or unreachable gateway gives a draft from keyword rules. A badly written address or an unexpected reply can still cause an error.
- **Tests:** pytest covers the starting verdicts, failed controls, expiry, refusals, the draft checks and some endpoints.
- **Not included:** real advisory feeds, real builds or a check at deploy time.
