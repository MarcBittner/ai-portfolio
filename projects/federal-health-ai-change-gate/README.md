# Federal Health AI Change Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://federal-health-ai-change-gate-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A coding assistant can write a change for a health system and then describe it more kindly
than it deserves. This gate reads the added code and sample records, compares them with the
description, and answers PASS or BLOCK.

**Live demo: [federal-health-ai-change-gate-demo.tanglement.ai](https://federal-health-ai-change-gate-demo.tanglement.ai)**

All code, patients and records are invented. This is not a certification of anything.

![The gate with a sample change chosen, showing its code, its description and its sample output](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/federal-health-ai-change-gate/docs/main.webp)

## Try it

1. Press **Patient lookup endpoint (Spring Boot)**, then **Run the gate**. The verdict is BLOCK with exit code 1. All the claims in its description are contradicted, and each finding shows the line.
2. Press **EHR export worker (Python)**, then **Run the gate**. It reports a token written in the code, a certificate check switched off and faults in the sample records.
3. Press **Export refactor with role check**, then **Run the gate**. The verdict is PASS and the claims it recognises hold.
4. Under **Ask the control library**, press **Search** with the prefilled text about a birth date in a log. The two audit controls come first.
5. Press **Run the self-test** to see each check try a bad example and a good one.

## What it does

| Part | What it does |
|---|---|
| Pick a change | Loads one of the sample changes with its code, description and any sample output |
| Gate result | The verdict, the claims marked holds or contradicted, and each finding with similar controls |
| Ask the control library | Finds the closest NIST 800-53 paraphrases for a sentence, with a score |
| Test the tests | Runs the checks on their own bad and good examples |
| Paste your own change | Takes your code, description and one FHIR or HL7 sample |

## Why it is built this way

- **Rules decide the verdict, and no model is called.** The checks are text patterns, so the same input gives the same answer. A pattern is easy to miss: a password written as a quoted dictionary key gets through.
- **The description is checked against the findings.** A few stated claims are recognised, such as parameterized queries or tests. "Holds" means only that the related check did not fire. "Includes tests" holds for code with no test at all.
- **Not each finding blocks.** A high finding or a contradicted claim gives BLOCK. A weak hash or a test that cannot fail is medium, and with an empty description either one alone passes. Claims are matched by words, so "no tests" still counts as a claim about tests.
- **Sample records are checked, for a few fields.** For a FHIR Patient: the id, birth date, gender and identifier system. For HL7: the MSH and PID segments. Other FHIR resource types pass, and a wrongly shaped Patient can make the request fail.
- **Controls are suggested by similarity.** A finding lists the closest paraphrases by shared words and letter groups. It is a pointer, not a compliance mapping.

![A blocked change with its claims marked contradicted and the findings below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/federal-health-ai-change-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Code checks]
  A --> O[FHIR and HL7 checks]
  C --> M[Claim matcher]
  O --> M
  M -->|contradicted claims| V[PASS or BLOCK]
  C -->|high findings| V
  O -->|high findings| V
  C --> I[Control index in memory]
  O --> I
  A --> I
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| Search | Hashed word and trigram vectors with cosine similarity, computed locally |
| Tests | pytest |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/federal-health-ai-change-gate
pip install -e ".[dev]"
pytest -q
uvicorn changegate.api:app --port 8080
```

## Technical details

- **What it reads:** text you give it. It does not run the code, and it does not produce the sample records itself.
- **Code checks, each for common forms only:** a secret in source, SQL built from strings, patient data in a log line, a Spring mapping or FastAPI method route with no authorization mark, MD5 or SHA-1 calls, certificate checks switched off, and a test that asserts something always true.
- **Authorization check:** for Spring it looks for `@PreAuthorize`, `@RolesAllowed` or `@Secured` on the mapping line or the three lines above. For FastAPI it reads `get`, `post`, `put`, `delete` and `patch` routes on `app` or `router` and looks for `Depends(` in their first four lines. A dependency that only opens a database satisfies it.
- **Pasted input limits:** code up to 20,000 characters and a description up to 2,000.
- **Privacy:** the app has no database and writes no file of what you paste.
- **Controls:** short paraphrases written for this demo, not NIST text. The vectors are not a neural model.
- **Data:** three sample changes, two of them with records, written in `samples.py`.
- **App endpoints:** `GET /`, `GET /api/changes`, `GET /api/controls`, `POST /api/validate`, `POST /api/validate/{id}`, `GET /api/controls/search`, `GET /api/selftest` and `GET /health`.
