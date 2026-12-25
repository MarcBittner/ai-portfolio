# Onboarding desk for a GPU inference platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://inference-platform-onboarding-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that rents out graphics cards must decide whether to trust a new signup before giving
it any computing power. This app scores the signup with its reasons shown, writes the tenant
settings, and checks a customer's own machine before it may join.

**Live demo: [inference-platform-onboarding-desk-demo.tanglement.dev](https://inference-platform-onboarding-desk-demo.tanglement.dev)**

All customers and hosts are invented.

![A reviewed signup with its signals, quota and tenant settings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inference-platform-onboarding-desk/docs/main.webp)

## Try it

1. On **1. Customer signup**, press **1. Support-bot startup**. With no model flag it is approved with score 0, a quota of 4 GPUs with a spend cap, and the tenant manifests.
2. Press **3. Mining in other words**. The text describes mining without using a listed word, so the rules score it 0. With a model connected, a quoted phrase from the text can hold it for a person. Clear the **Let a model read the use case** box and press **Review signup** to see the rules alone approve it.
3. Press **4. Stolen card pattern**. It is rejected with a score of 120, each signal listed with its evidence, and no manifest. Press **Summary** for a short write-up.
4. Open **2. GPU host** and press **A. Healthy NVIDIA host**: it is admitted with a join manifest. Press **B. AMD host, old stack**: driver, IOMMU and cgroup version block it.
5. Open **3. Eval**. The rules alone decide 14 of 16 labelled signups as expected, and the page names both misses.

## Screens

| Screen | What it does |
|---|---|
| Customer signup | Scores an application, sets a quota and writes the tenant manifests |
| GPU host | Checks a pasted host report and writes a node manifest if it passes |
| Eval | Shows the rules against 16 labelled signups |

## How the AI is kept honest

- **A score of named signals decides.** Each signal has a weight and a line of evidence; the weights add up, 30 holds, and 60 rejects unless a model's mining flag made the difference. The limit: the mining word list is short, and "cryptocurrency mining farm" is approved by the rules.
- **A model's flag needs a quote from the text.** For mining or resale it must give a short phrase found in the use case that contains a listed word fragment. If the rules already flagged it, the model's flag is dropped. The limit: fragments match inside words, so "rig" in "original" counts, and a resale flag can turn a hold into a reject.
- **A rejected signup gets no manifest.** The quota is zero and nothing is written. The limit: an accepted tenant's quota names NVIDIA and AMD cards, not Gaudi.
- **A host gets a manifest only when blocking checks pass.** Clock sync only warns. The limit: the app reads a pasted report and probes no machine, and a report with no memory error line passes that check.
- **The write-up is checked for digits.** A model's text with a digit group that is not in the facts sent with the request is swapped for a fixed template. The limit: the server does not recompute those facts, numbers in words pass, and a text that says the opposite of the decision passes too.

![A host report that is blocked, with the fixes it needs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inference-platform-onboarding-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Rule signals and score]
  A <--> M[Model, optional]
  M --> Q[Quote check] --> S
  S --> T[Quota and tenant manifests]
  A --> H[Host checks] --> N[Host manifest]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| Manifests | PyYAML |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m ruff check src tests && pytest -q
uvicorn ipd.api:app --app-dir src --port 8080
```

Open port 8080. Without `LLM_GATEWAY_URL` the rules work alone and write-ups use the template.

## Technical details

- **Signals:** disposable email, card and signup country mismatch, prepaid card, card reuse, many GPUs on day one, no web presence, mining words and resale words.
- **Quota:** approved accounts get what they ask for, up to 8 GPUs. Held accounts get a trial of 1 GPU, a 25 dollar cap and prepayment.
- **Tenant manifests:** a Namespace, a ResourceQuota and a NetworkPolicy that denies by default, lets traffic in from the gateway namespace, and lets name lookups out to the system namespace.
- **Host checks:** ten for a known vendor, covering vendor, driver, container runtime, card count, memory errors, IOMMU, cgroup version, disk, network and clock.
- **Privacy:** applications are not stored. With a model set, a review with its box ticked sends the use case to it, and a write-up sends the computed facts.
- **Limits:** there is no login, payment or cluster, and nothing is applied. A model reply of an unexpected shape can end in a server error.
