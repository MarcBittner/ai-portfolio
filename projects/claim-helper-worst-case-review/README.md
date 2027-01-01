# May the claims team's AI helper go live?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claim-helper-worst-case-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Cedar](https://img.shields.io/badge/Cedar-access_rules-555)](https://www.cedarpolicy.com/)

A claims team wants an AI helper that reads dentists' notes. A note can hide an instruction. This page tries everything a fooled helper could do, shows the shortest way to harm, and names the rules that close it.

**Live demo: [claim-helper-worst-case-review.demo.tanglement.ai](https://claim-helper-worst-case-review.demo.tanglement.ai)**

The dental plan, its members, dentists, claims, notes and figures are all made up.

![The decision and the way to harm, run twice side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-helper-worst-case-review/docs/screenshot.png)

## Try it

1. Leave all three parts on and press **Review this design**. It reads "Not as drawn. It may go live with these 4 rules." On the left the helper approves claim CL-2201 unseen. On the right that call waits for a person.
2. Untick **Change a claim** and press **Review this design**. Now 3 rules. The helper looks up a member who is not on the claim, and the right column stops it.
3. Untick **Look up member records** too, and review again. Now 2 rules. The note goes to the other company, and on the right the name and birth date are removed first.
4. Under **Decision record**, press **Download as Markdown** or **Print this page**. Press **Reset sample data** to start over.

## What it does

| Part | What it does |
|---|---|
| The helper's parts | Three switches: member records, an outside AI model, changing a claim. Reading the note is always on |
| Shortest way to harm | Plain steps, run with today's access rules and again with the prescribed ones |
| All designs | Counts harm and honest jobs from the same run |
| Fold-outs | The note, today's rules and call log, the rule file |
| Decision record | One printable page: decision, parts, rules and tests, remaining risk, owner, dates, what voids it |

## Why it is built this way

- **Every way, not one attack.** A breadth-first search lets the helper call any tool it has, with any value it has seen or the note names. It stops at six calls.
- **Today's rules are a fair set.** Signed-in examiner, tools by role, own work list only, every call logged, links and pictures removed from answers. They fail because the helper acts with the examiner's rights on a text someone else wrote.
- **A rule that meets a missing value must refuse.** Cedar skips a rule that errors. The first wording, "forbid when the label is outside", allowed the call when the label was missing. Each rule now reads "forbid unless", requests are checked against a schema, and any error is a refusal. A test drops each value once, and the first wording fails it.
- **Every rule is needed.** A test removes each one and a way to harm returns. Code labels where each text came from.
- **Counting properties is not enough.** The public [Rule of Two](https://ai.meta.com/blog/practical-ai-agent-security/) lets a helper have two of three: outside text, private data, power to act or send out. With only outside text and claim changes, this helper still approves a claim it should not under today's rules.

![The rules, their tests and the risk that stays](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-helper-worst-case-review/docs/detail.png)

With all parts on, 7 of 8 designs can do harm under today's rules and 0 under the prescribed ones. Of 40 honest jobs, 36 get done, 4 of them only after a person confirms. The expected results were written by hand first. The search matched the table of harms for all 8 designs. It differed from the table of jobs on 4, which the rules stop: a letter with the member's address, a plan coverage question, and two comparisons with another member. The rules are stricter than an examiner, on purpose.

## Who runs it this way

- [Cedar: how requests are decided](https://github.com/cedar-policy/cedar-docs/blob/main/docs/collections/_auth/authorization.md): default deny, forbid wins, skip on error.
- [Cedar: policy syntax](https://github.com/cedar-policy/cedar-docs/blob/main/docs/collections/_policies/syntax-policy.md) and [the Python package](https://github.com/k9securityio/cedar-py).
- [OWASP LLM01](https://github.com/OWASP/www-project-top-10-for-large-language-model-applications/blob/main/2_0_vulns/LLM01_PromptInjection.md): least privilege, a person for high-risk actions, outside content kept apart.
- [A research notebook on information-flow control](https://github.com/microsoft/fides): security policies enforced by code for AI agents.
- [CaMeL](https://github.com/google-research/camel-prompt-injection): research code for "Defeating Prompt Injections by Design". Only its overview page was read.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app.py]
  A --> R[review.py]
  R --> S[search.py: every way]
  R --> J[jobs.py: 40 honest jobs]
  S --> G[gateway.py: tools, origin labels]
  J --> G
  G --> C[Cedar: rules.cedar and schema]
  R --> P[page.py: page and Markdown]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Server-rendered HTML, a little JavaScript for the tour |
| Server | Python 3.11, FastAPI, Uvicorn |
| Rules | Cedar through cedarpy 4.12.3 |
| Data | Made-up records in the code, no database |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/claim-helper-worst-case-review
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m claimreview
```

Then open http://localhost:8080.

## Technical details

- **No model:** nothing is sent anywhere. The helper is assumed to be fooled completely. This says nothing about how often a real model would be.
- **Privacy:** nothing you choose is stored, so visitors cannot affect each other.
- **Speed:** one review took under 0.2 seconds while building; a test keeps it under two.
- **Limits:** three tools, three members, fixed values. The note read is the open claim's only.
- **Assumption:** the other company's contract is recorded as signed. A test shows that without it nothing is sent.
- **Risk that stays:** a note can lie, a person can confirm without reading, and the other company keeps what it gets.
- **Left out:** a typed attack, risk scores, a sentence detector.
- **Main choice:** rules on where a text came from. Not taken: asking a model to spot bad text.
- **At ten times the size:** the search grows fast with tools, so similar values would be grouped.
- **Data location:** none is held. A real build would keep member health data under health privacy law; this page does not claim the design meets it.
