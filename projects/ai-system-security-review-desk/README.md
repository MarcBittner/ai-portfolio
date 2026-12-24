# AI system security review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-system-security-review-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams ship assistants that read mail, search documents and take actions, and someone has to say
whether each one is safe to release. You describe a system in a short text file, and this app lists
the risks and says yes or no.

**Live demo: [ai-system-security-review-desk.demo.tanglement.ai](https://ai-system-security-review-desk.demo.tanglement.ai)**

All systems shown are invented. No model is called.

![The review of a support agent with a blocked gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-system-security-review-desk/docs/main.webp)

## Try it

1. The page opens on the customer support agent. The gate reads blocked and the red team stops 0 of 8 attacks.
2. Press **Add every missing safeguard**. The gate passes and 7 of 8 attacks are stopped. The one that gets through is a reworded override with no trigger words.
3. Press "External meeting transcription service". The blocking risks are about the supplier's data handling and unredacted personal data.
4. Press **Show Security Operations alerts**. Three alerts appear, each with a next step.
5. Go back to the support agent, change `per_user_acl: false` to `true` in the text box and press **Run security review**. Risk T06 reads mitigated.

## What it does

| Part | What it does |
|---|---|
| Manifest box | A YAML description of one system that you can edit |
| Risk register | Threats that apply, with a rating, status and references, and a due date while open |
| AI red team | Sample attacks run against the safeguards the file declares |
| Requirements | A checklist of safeguards for the system |
| Gate | Blocks on an open Critical or High risk without an accepted exception, or on an unknown safeguard name |
| Alerts | Abuse alerts from a fixed sample of application events |

## Why it is built this way

- **The attacked model is simulated.** It is assumed to obey whatever reaches it, so the result measures the safeguards. The limit: tool approval is modelled, so its attack only shows that approval was declared.
- **The gate is plain code.** An open Critical or High risk blocks the release unless a High one is excepted, and so does a safeguard name it does not know. The limit: it trusts what the file says is in place.
- **Each risk carries references.** A risk names an OWASP LLM Top 10 entry, a MITRE ATLAS technique and a NIST AI RMF function. The limit: it is a starter mapping, not an audit.

![The same system after adding the safeguards](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-system-security-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  M[(YAML manifests)] --> A
  A --> E[Register, gate and requirements]
  A --> R[Red team over guard functions]
  A --> D[Alert rules over sample events]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Input | YAML files checked against a schema that refuses unknown keys |
| Data | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
uvicorn aisec.api:app --port 8080
```

As a pipeline step, `python -m aisec systems/*.yaml` exits with a failing status when a system is blocked. The sample support agent is blocked, so it fails here.

## Technical details

- **Ratings:** impact times likelihood, where likelihood comes from exposure: internet, partner or internal.
- **Filters:** three small pattern filters, for injected phrases, for mail addresses and account numbers, and for links. Each has gaps.
- **Alerts:** three rules over sample events: repeated injection, tool probing and a token spike.
- **Not included:** a real model or tool calls, sign-in, storage.
