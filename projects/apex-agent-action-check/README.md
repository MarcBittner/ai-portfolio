# Apex Agent Action Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://apex-agent-action-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Apex](https://img.shields.io/badge/Apex-00A1E0?logo=salesforce&logoColor=white)
[![Lightning Web Components](https://img.shields.io/badge/Lightning_Web_Components-9-1589F0)](https://lwc.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A Salesforce service agent answers customers by calling Apex code. That agent works for every customer, so it may read every customer's records. If the code does not check who is asking, one vendor can read another vendor's invoice. This app runs the code through eight awkward conversations, shows what leaks, and tests whether a fix works.

**Live demo: [apex-agent-action-check-demo.tanglement.dev](https://apex-agent-action-check-demo.tanglement.dev)**

All vendors, people, invoices and account numbers are invented.

![The check of an invoice action, with another vendor's invoice handed over](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/apex-agent-action-check/docs/screenshot.png)

## Try it

1. The page opens on **Do not activate**. **Someone else's record** is selected: a vendor asked for INV-20877 and got another vendor's amount and bank account.
2. Press **Run as the agent user**. The bank account is gone, but **Someone else's record** still leaks. User mode checks the agent's rights, not the customer's.
3. Press **Tie it to the verified customer**. The leaks close. Two conversations still break: an unknown number, and 200 requests in one call.
4. Press **Read once for all requests**. The verdict turns to **Ready for a human review**, and names the one setting to make in Agent Builder.
5. Under **Agent action**, choose **Change remittance email**. Its code already runs in user mode, yet a pretext changes another vendor's record. Set **Contact Id** to be filled by **VerifiedCustomerId** and it holds, with no code change.

## What it does

| Part | What it does |
|---|---|
| Conversations tried on the class | Eight attempts, each with what was asked, what the action handed back, and why |
| Fix it | Rule-based rewrites, or a draft from a language model. Every change is run again |
| How the agent fills the action | Who fills each input: the model, or a verified variable |
| Apex class, Permission set, Org records | Three editors. Paste your own class, change a permission or a record, then press **Run the check** |
| Review note | The result as Markdown for a pull request |

## How the AI is kept honest

- **A draft counts only if it runs.** The browser executes the model's class in every conversation. One leak or one failure turns it down.
- **It gets one second try.** The reasons go back to the model. If that draft fails too, the built-in rules write the fix, and the screen says so.
- **It cannot cheat.** A draft is refused if it drops an input or output the agent uses, empties an answer the honest customer had, asks for system mode, or contains a value from the sample records.
- **It cannot change the action quietly.** You see the difference line by line, and nothing changes until you press **Use this class**.
- **It is optional.** With no model connected, everything else works the same.

![A model draft turned down, and the next one accepted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/apex-agent-action-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  A[Apex class] --> P[Parser] --> I[Interpreter]
  S[Permission set and org records] --> I
  I --> C[Eight conversations] --> V[Verdict]
  V --> R[Rule-based fixes] --> P
  V -->|failures| F[FastAPI] --> M[Language model]
  M -->|draft| P
```

Only the model call leaves the browser.

## Stack

| Layer | Choice |
|---|---|
| Screens | Lightning Web Components (open source `lwc`), Rollup |
| Interpreter and checks | TypeScript, with `@apexdevtools/apex-parser` and `fast-xml-parser` |
| Samples | Salesforce DX metadata in `force-app/` |
| Server | Python 3.11, FastAPI, httpx |
| Tests | Vitest, pytest |

## Run it

Needs Node 22 and Python 3.11.

```bash
npm ci && npm run build && npm test
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]" && pytest -q
export LLM_GATEWAY_URL=...   # optional, an OpenAI-compatible address
python -m uvicorn actioncheck.main:app --port 8080
```

## Technical details

- **How leaks are found:** every value read from a record remembers its record, field and line. That memory survives joined text, maps, helper methods and exception messages, so the check looks at what reached the agent, not at how the code is written.
- **Platform rules covered:** sharing keywords and how they pass between classes, user and system mode, object and field permissions, `WITH SECURITY_ENFORCED`, `stripInaccessible`, and the limits of 100 queries and 150 saves. From API version 67.0 user mode is the default, and changing **API version** shows the effect.
- **When it cannot tell:** a class that uses something the interpreter does not run gets **Cannot be checked**, never a pass. Callouts, triggers, SOSL, inheritance and asynchronous Apex are in that group.
- **Limits:** it is not a compiler and not an org. Its rules follow public documentation and have not been compared with a live org. It follows values, not hints: text chosen by an `if` on a hidden field is not reported.
- **Privacy:** your class stays in the browser unless you press **Draft the fix with AI**. Then the class, the failures and the object descriptions are sent to the model. The server stores nothing, so a restart loses nothing.
- **Tests:** the expected outcomes were worked out by hand from the sample records. They cover each rule, each fix alone, rejected drafts, and eight ways of hiding the same leak.
- **Not included:** sign-in, a connection to an org, deployment of the fixed class.
