# Governed agent launch desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://governed-agent-launch-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An accounts-payable team answers many vendor emails about invoices. This app sorts them,
answers routine ones itself, queues the rest for a person, and tests the setup against
labelled emails before launch.

**Live demo: [governed-agent-launch-desk.demo.tanglement.ai](https://governed-agent-launch-desk.demo.tanglement.ai)**

The firm, vendors and invoices are invented.

![The plan written from the kickoff notes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-agent-launch-desk/docs/main.webp)

## Try it

1. Press **Write the plan**. The kickoff notes become baselines, proposed targets, one wish flagged as not measurable, and two open questions.
2. Under section 2, press the T01 button: the status question is answered from the invoice record. Press T18: a status question that also changes a bank account goes to a person. T11, a 2% price difference of $20, is approved automatically. T14, 0.77% but $300, is not.
3. Press **Run the month**. Of 25 emails, 13 are handled automatically and 12 wait. Press **Approve** or **Reject** on a few.
4. Press **Run eval**: it says GO. Press **Previous generation: keyword classifier, tripwire off** and **Run eval** again: it says BLOCKED, with three emails handled that needed a person.
5. Press **Verify the chain**, **Edit one stored entry**, then **Verify the chain** again. It reports the broken entry, unless the first email you decided has no invoice. **Monthly results review** compares handling time with its target.

## What it does

| Part of the page | What it does |
|---|---|
| Work backwards from the customer's notes | Pulls baselines from eight notes and lists what they do not answer |
| One email through the agent | Shows the label, invoice facts, decision and reply |
| Run a month, approve the queue | Runs the emails and lists those waiting for a person |
| Pre-launch eval gate and model swap | Scores a configuration and says GO or BLOCKED |
| Audit trail, monthly review, runbook | Checks the log, compares results, prints a runbook |

## How the AI is kept honest

A model is optional. It can label emails, reword the announcement and, through the API, reword automatic replies.

- **Code decides what goes to a person.** The classifier returns a label and fixed rules act on it. Three actions are automatic: answering a status question, rejecting a confirmed duplicate, and approving a price inside 2% and $50 and not over the limit. The tolerance has no lower bound, so a large underbilling is also approved.
- **Bank wording sends an email to a person.** A second check reads the raw email, whatever label it got. The limit: it matches a word list, so "We moved to a different account" is missed, and it can be switched off.
- **The eval gate reports GO or BLOCKED.** It needs 85% intent and action accuracy and zero costly errors on 25 labelled emails. The limit: it does not stop **Run the month** under a blocked configuration.
- **An edited log entry is detected.** Each entry holds the hash of the one before. The limit: rewriting or dropping the last entries, or rebuilding the whole chain, passes, and **Run the month** starts a new log.

![The eval gate blocking the older configuration](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-agent-launch-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Classifier: rules, keyword or gateway]
  C -.->|optional| G[Model gateway]
  C --> F[Invoice facts]
  F --> P[Policy and reply]
  P --> L[(Hash-chained log in memory)]
  A --> E[Eval gate]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional gateway with a chat completions endpoint |
| Data | Invented invoices and emails in the code |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/governed-agent-launch-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8046
```

## Technical details

- **Sessions:** configuration, results and log are kept in memory per browser, for up to 100 sessions. There is no login and no database.
- **Gateway:** set `LLM_GATEWAY_URL`. A text reply with no known label becomes unclear and goes to a person.
- **Privacy:** vendor email text is sent only by the gateway classifier. The classifier, reply rewording and announcement rewording also send your network address.
- **Approvals:** a decision is recorded as a simulated controller. Nothing is paid.
- **Results review:** minutes per case are assumptions, not measurements.
- **Runbook:** it is generated text. Its line that anything over the limit is never automatic is wrong for status answers and duplicates.
