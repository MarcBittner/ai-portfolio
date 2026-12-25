# Government region promotion check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://govcloud-promotion-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Software that passed its tests may still break the rules of a government cloud region. This
app compares the tested settings with the copy meant for that region. It lists what has to
change before the release goes in, and what is meant to differ.

**Live demo: [govcloud-promotion-check.demo.tanglement.ai](https://govcloud-promotion-check.demo.tanglement.ai)**

The sample releases and account numbers are invented. No real cloud is touched.

![A blocked first deploy with each required change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/govcloud-promotion-check/docs/main.webp)

## Try it

1. **First deploy of the region** opens by itself and is blocked. Each row says where, why and what to change it to.
2. Press **Draft the note to the platform team**. The label on the note says whether a model or a template wrote it. This can take a while.
3. Press **Apply the required changes and re-check**. The verdict turns to "READY".
4. Open **After a night-time hotfix**. It shows hand edits: a build staging did not test, certificate checks switched off, a lost alert address and a changed replica count.
5. Open **A clean release** and then "Differences that are correct" to see what is allowed to differ.

## What it does

| Part | What it does |
|---|---|
| Sample releases | Three prepared cases, each with a verdict |
| Draft the note to the platform team | Writes a change note from the findings |
| Apply the required changes and re-check | Changes a copy of the sample and compares again |
| Differences that are correct | Lists differences in settings that are expected to change |
| Compare your own | Takes two pieces of JSON and gives the same report |

## How the AI is kept honest

- **Code decides whether a release is blocked.** Fixed rules compare the two configs, and the model only writes the note. The limit: the rules are a demo policy and look at setting names and text patterns, not at a real cloud.
- **A model note is checked for finding numbers.** It is kept only if each required change number is in it and no unknown one is. The limit: only numbers written like F1 are read, and the wording is not checked, so wrong advice can pass.
- **Expected differences are kept apart from drift.** Region, image, role, key and storage address may differ if no rule is broken. The limit: a wrong role or key that passes the rules is listed as correct.
- **Too many or nested values are refused.** A config needs 1 to 40 components, each with up to 40 plain values. The limit: some odd values, such as infinity, break the request instead.

![The hotfix case with a review item and three required changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/govcloud-promotion-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[Sample releases] --> A
  A --> R[Rules]
  R --> A
  A -->|note, if configured| M[Model gateway]
  M --> C[Finding number check]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Rules | Plain Python |
| Page | One static HTML file with inline script |
| AI | An optional model gateway, called over HTTP |
| Data | Sample releases built in code, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/govcloud-promotion-check
pip install -e '.[dev]'
pytest -q
uvicorn promotion_check.app:app --port 8080
```

Then open port 8080 on your machine. Set `LLM_GATEWAY_URL` to use a model. Without it the template writes the note.

## Technical details

- **Rules:** they look at image names, ARN text, the region setting, the storage address, settings ending in `_url`, TLS settings, public access, log retention, secret names, and settings or whole components missing from the copy.
- **Review, not blocking:** most other changed settings, and components that staging does not have. The rules do not look at the settings of such a component. Crafted or unusual values can pass the rules.
- **Basis:** the rules are modelled on common federal requirements. They are not a FedRAMP control mapping.
- **Note:** the model is given at most ten findings.
- **Privacy:** no sign-in. The note is drafted for the sample releases, so pasted JSON does not go to the model.
- **Not included:** reading a live cluster or account.
