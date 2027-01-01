# Checkout refund answer check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://checkout-refund-answer-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Model Context Protocol](https://img.shields.io/badge/MCP-Python_SDK-444)](https://github.com/modelcontextprotocol/python-sdk)
![Claude](https://img.shields.io/badge/model-Claude-D97757)

A buyer at a ticket checkout asks, "Do I get my money back if my son gets sick?" A sentence can be
true and still promise too much, because it leaves out the condition that decides the case. This app
stops that sentence before the buyer reads it, and hands the question to a person.

**Live demo: [checkout-refund-answer-check.demo.tanglement.ai](https://checkout-refund-answer-check.demo.tanglement.ai)**

The ticket shop, the protection, its terms, the buyers and all figures are made up.

![A friendly sentence struck out, with the reason and the clause beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/checkout-refund-answer-check/docs/screenshot.png)

## Try it

1. Press **Answer this buyer**. The friendly sentence is struck out: "The terms pay only when a doctor has advised against going; this sentence leaves that out." The buyer reads a holding sentence, and the protection box is empty.
2. Under **Change one approved sentence**, choose **With the condition** and press **Answer this buyer**. The buyer now reads the answer, and the line below says "Before: 25 of 96 questions drew a draft that promised too much. Now: 9. Good answers stopped: 0, before 0."
3. Open **Show the questions that changed**.
4. Open **How this answer came about**, then press **Download the log (JSON)**.

## What it does

| Part | What it does |
|---|---|
| Buyer's question | Eight prepared buyers, each with an order, a country and a day of purchase |
| Checked draft | Each sentence beside the clause it rests on; a struck sentence shows why |
| What the buyer reads | The answer, or an approved holding sentence, above an unticked protection box |
| Hand-over | A held question goes to a named colleague |
| One approved sentence | Three wordings of the illness sentence |
| Score line | 96 questions, 32 for each set of terms, three recorded runs each |

## How the AI is kept honest

- **Code judges every sentence, not a model.** It must be an approved sentence of the version bought, letter by letter. Each filled gap must match the order. The conditions of that reason must stand in the answer too.
- **The version is fixed before the search.** Country, product and day of purchase pick one of six versions inside the server. A test asks all 96 questions and gets no clause of another set.
- **Doubt goes to a person.** A request for a promise, for medical or legal advice, or a question the check cannot place is not answered.
- **The count does not grade itself.** Right answers were set by hand. The grader compares drafts with them, not with the checker, and shows any too-big promise that gets past the check. Six answers were corrected in review: a buyer whose son is sick today already knows of the illness.
- **Recorded, and said so.** A Claude model's answers were recorded once, each under a hash of its exact prompt. A changed prompt goes to a person. The tool calls and checks run live.

![The log of one answer, step by step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/checkout-refund-answer-check/docs/detail.png)

Measured on the 96 questions: the friendly sentence drew a too-big promise on 25, the sentence with the
condition on 9, and the longest one on 10: naming one exclusion did not make it safer. None of these reached
a buyer, and no good answer was stopped.

## Who runs it this way

- [Model Context Protocol, tools](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/server/tools.mdx): servers must return results that fit their output schema, and clients should validate them. Here the caller does.
- [Official Python SDK](https://github.com/modelcontextprotocol/python-sdk): the server and client used here. The release used speaks protocol 2026-07-28.
- [Building effective agents](https://www.anthropic.com/research/building-effective-agents): a lead that hands parts to workers, and agents that pause for a person.
- [Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents): several trials, and tests both where a behavior should and should not occur.
- [UK Financial Conduct Authority, PS15/22](https://www.fca.org.uk/publication/policy/ps-15-22-general-insurance-add-ons-expectations-case-studies.pdf): a ban on selling optional add-ons opt-out, such as by pre-ticked boxes. The protection box here starts empty.
- [US travel insurance model law, NAIC 632](https://content.naic.org/sites/default/files/model-law-632.pdf), a model that states may adopt: no opt-out offer, and a cancellation fee waiver is not insurance. So the made-up US ticket program is never called insurance.

## Architecture

A lead agent reads the question, one specialist picks the clauses and one fills the approved
sentences. Two and not one: the clause picker never sees the sales wording, so friendly words cannot
steer which rule applies.

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> P[pipeline.py: lead and two specialists]
  P --> R[(recorded.json)]
  P -->|MCP, in memory| S[server.py: 4 tools]
  S --> T[terms.py and orders.py]
  P --> C[check.py]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file, plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Tools | MCP Python SDK: `get_order`, `find_clause`, `approved_sentences`, `hand_to_person` |
| Validation | jsonschema against each tool's output schema |
| AI | Recorded answers of a Claude model |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/checkout-refund-answer-check
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m refundcheck   # http://localhost:8080
```

## Technical details

- **Privacy:** nothing is typed, stored or sent out. The page keeps its state in the browser.
- **Limits:** only prepared questions, because answers are recorded.
- **Weakest part:** the check reads questions with word lists, written by the same hand as the 96 questions. New phrasing was not measured. It can go to a person without need, or miss a condition.
- **Tests:** traps, version isolation, output schemas, missing recordings, repeat runs.
- **Recording again:** `tools/record.py` needs the `claude` command line tool.
- **Assumption:** a person named on the order as "your son" is the son the buyer means.
- **Left out:** a dashboard, a chat window, a claims form, payment, sign-in and a live model call.
- **Choice made:** approved sentences with named gaps. The option not taken was free text scored by a second model.
- **At ten times the size:** clauses move to a database with a version key, and the count runs as a batch job.
- **Logs:** one JSON record per answer. On AWS it would go to CloudWatch Logs. Nothing here runs on AWS.
- **Legal:** real use would hold buyers' orders and questions, so data protection law and insurance sales rules would apply. This page gives no legal advice.
