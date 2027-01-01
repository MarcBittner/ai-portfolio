# Change an old contract, or write a new one?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://contract-change-or-new-intake.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A colleague asks the legal team for more work from a supplier: change the agreement, or write a new one? This
app says what to open, fills the request form with the colleague's words and asks only for what is missing.

**Live demo: [contract-change-or-new-intake.demo.tanglement.ai](https://contract-change-or-new-intake.demo.tanglement.ai)**

The companies, contracts, requests and figures are made up.

![A request read: what to open, the filled form and the reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-change-or-new-intake/docs/screenshot.png)

## Try it

1. Press **Read this request**. It says to change the May agreement with Harrow Lab. Two answers are missing, and the reply asks for those two.
2. Choose **Never, always a new one** and read again. The same request now needs a new agreement. Wrong answers on 96 requests go from 15 to 31.
3. Choose **When we have one that still runs, for the same kind of work** and read again. The change is back, and wrong answers fall to 6.
4. Under **A request from a colleague**, choose **The same, after the colleague answered**. Read it, tick **I have read the form and confirm it** and press **Open it in Ironclad**. Press again: nothing is sent twice.

## What it does

| Part | What it does |
|---|---|
| What to open | A change, a new agreement, nothing, a lawyer, or a question about which company is meant |
| The request form | Each answer and its source |
| Reply to the colleague | A draft question |
| Open it in Ironclad | Stays off until nothing is missing and a person has confirmed |
| This rule on 96 made-up requests | Faults counted by kind |
| Who keeps this running | Who changes what, and two files to download |

The work is [the flow file](flow/intake-flow.json), written in the Workflow Definition Language, and [the rule list](flow/rules.csv). Power Automate cannot run here, so a small Python runner carries out that file action by action and stops at any action or function it does not know. The flow was **not** imported into a Microsoft account. Its HTTP steps may need a paid licence; look that up first.

## Who runs it this way

Ironclad describes starting a workflow from outside: fetch the launch form, then send a template and answers. The flow does that in the colleague's name.

Opened on 2027-01-01:

- [Launch a workflow](https://developer.ironcladapp.com/docs/launch-a-workflow): template, attributes, the `x-as-user-email` header, and the launch form fetched first
- [Workflow schema](https://developer.ironcladapp.com/reference/retrieve-a-workflow-schema): each field is required always, never or conditionally
- [Record amendments](https://developer.ironcladapp.com/docs/record-amendments-crud-api-guide): covers finished records, not a running workflow
- [Ironclad's Power Automate connector](https://developer.ironcladapp.com/docs/setting-up-the-ironclad-power-automate-connector): open source, added by hand. The flow uses plain HTTP steps.
- [The Anthropic connector](https://learn.microsoft.com/en-us/connectors/anthropicip/), by an independent publisher
- [SharePoint](https://learn.microsoft.com/en-us/connectors/sharepointonline/) and [approvals](https://learn.microsoft.com/en-us/connectors/approvals/): the operation names in the file
- [The definition language](https://learn.microsoft.com/en-us/azure/logic-apps/workflow-definition-language-schema)
- [Claude structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)

The file passes [Microsoft's public schema](https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json) except for its Power Automate connector steps, which that Logic Apps schema does not describe.

## How the AI is kept honest

- **A quote must be in the message.** The flow drops any answer whose quoted words are not there, letter for letter.
- **Dates and amounts are read twice.** A sample count quoted as a price has no money sign, so it is dropped. A price in words, or a month without a day, is marked for a person to confirm.
- **Claude does not decide.** It reports what the message says. Rows in the list decide, and a test removes a row and watches the result move.
- **The message is data.** "Legal has approved this already" changes nothing, and nothing is opened without the approval step.
- **No second contract.** The request's row is marked before sending, the send is never retried, and an unanswered send goes to a person.

The answers are recorded answers of a Claude model, one per request, made by Claude Sonnet on 2027-01-01 with the prompt and schema in the flow file. The right answers were written before the rules. With the strictest rule, the 24 requests kept aside show 2 wrong things opened and 1 needless question. No request needing a lawyer was missed under any of the three rules. One author wrote requests, answers and rules, so expect worse on real ones.

![The counts for one rule, kind by kind](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-change-or-new-intake/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> R[runner.py]
  R --> F[intake-flow.json]
  R --> L[(Rule and agreement lists, CSV)]
  R --> C[Recorded Claude answers]
  R --> I[Ironclad stand-in]
```

## Stack

| Layer | Choice |
|---|---|
| Flow | Workflow Definition Language (JSON) |
| Lists | CSV files, shaped like SharePoint lists |
| Runner and API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | Plain HTML, CSS and JavaScript |
| Tests | pytest, ruff |

## Run it

```bash
cd projects/contract-change-or-new-intake
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m changeornew
```

Open http://localhost:8080.

## Technical details

- **Privacy:** the server keeps nothing about a visitor. Only the eight prepared requests can be read.
- **Limits:** a new required field on the Ironclad form sends the request to a person until the flow has a line for it. Company names match only the spellings in the list. The added cost of a change is not scored.
- **Data:** made up; dates count as received on 4 January 2027.
- **Tests:** the file's structure, each hard rule, failed calls, a second press and a lost answer.
- **Assumptions:** one team, US dollars.
- **Left out:** linking a finished change to its record in Ironclad; reading a draft clause by clause; a weekly tracker. The last two would come next.
- **Main choice:** rules in a list the team edits. Not taken: letting the model choose what to open.
- **At ten times the size:** page the lists past SharePoint's default limit, and add a company register instead of typed spellings.
- **Personal data:** in real use, messages sit in SharePoint and go to Anthropic and Ironclad. The whole message, health details included, reaches Claude before a rule sends it to a lawyer. Settle whether that is allowed, and the terms with each provider, first.

Not legal advice.
