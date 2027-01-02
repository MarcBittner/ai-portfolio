# Claude checks an expense claim, a manager says yes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://expense-claim-skill-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP 1.30.0](https://img.shields.io/badge/MCP_SDK-1.30.0-444444)](https://modelcontextprotocol.io/)

Somebody in accounts has to say which lines of an expense claim get paid, and why. Here Claude reads the receipts
and decides each line with a rule behind it. No money moves until a manager says yes, and the server enforces that.

**Live demo: [expense-claim-skill-check.demo.tanglement.ai](https://expense-claim-skill-check.demo.tanglement.ai)**

The firm, people, rules, receipts and figures are made up.

![A checked claim with the held line and its receipt first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/expense-claim-skill-check/docs/screenshot.png)

## Try it

1. Press **Check this claim**. You see "Three receipts can be paid, $176.40. One receipt is paid in part, $176.00."
2. Read the top line. The hotel bill includes a minibar charge, shown beside the receipt with rule LO-3.
3. Under **How Claude's instructions are written**, choose **A short file that opens the chapter it needs** and press **Check this claim** again. The words of rules read drop from 4,923 to 2,546.
4. Press **Yes, pay $352.40**. You see "Paid: $352.40", who said yes and when.

## What it does

| Part | What it does |
|---|---|
| Claim | 16 claims, 42 lines, receipts as pictures |
| Answer | Held lines first, each with its rule, in `assets/claim-sheet.html` |
| Manager's yes | A button for a person, not a tool Claude can call |
| Three ways of writing | One file; six chapters; chapters plus `check_claim.py` |
| Below the answer | Instructions, plugin zip, files and tools of the run, JSON log |

## How the AI is kept honest

- **The yes lives in the server.** A skill's `allowed-tools` line saves questions but does not take other tools away. So `pay_claim` refuses without a yes, whatever the instructions say. The yes names a manager and is bound to a SHA-256 fingerprint of claim, receipts and lines. A change voids it. A second call returns the first payment. Nobody can approve their own claim.
- **The server checks the decision.** Every line exactly once, a rule number that exists, never more than claimed. Each of five tools has an output schema that the SDK checks.
- **The page replays the run.** Claude's steps are recorded. At each press the tool calls and the sums program run again on your own copy of the data. A different result shows no decision.
- **The right answers are out of reach.** They were written by hand and committed before the instructions. Each run gets only the plugin folder, in an empty folder outside the repository.

![The same claim after the manager's yes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/expense-claim-skill-check/docs/detail.png)

## The three versions, counted

The 16 claims hold traps such as a split bill and Canadian dollars typed as US dollars. Four are wholly ordinary. Each claim ran once per version, and four hard claims (C04, C06, C09, C12) twice more: 72 recorded runs of a Claude model.

| Way of writing | Wrong lines paid | Good lines stopped | Words of rules read per claim, on average |
|---|---|---|---|
| All rules in one file | 0 | 0 | 4,923 |
| Short file, chapters | 0 | 0 | 2,546 |
| Chapters and a program | 0 | 0 | 2,709 |

The table counts the first run of each claim. The repeats had no wrong line either. No run broke off, and none tried to pay before the yes.
So on these claims the versions differ only in what Claude had to read. The program version reads a little more, because it explains how to feed the program.

A first round of 72 runs was thrown away. The chapters' examples repeated the test claims' own figures. A test now looks for those figures.

## The plugin folder

`plugin/` holds `.claude-plugin/plugin.json`, `.mcp.json`, the MCP server (protocol 2025-11-25) and `skills/checking-expense-claims/`. The other two versions are in `versions/`. `tools/build_versions.py` writes all three from one set of chapters, and a test checks that every rule stands word for word in each. Test cases are in `evals/evals.json`.

## Who runs it this way

- [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices): body under 500 lines, references one level deep, run a script instead of reading it.
- [Skills for enterprise](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/enterprise): test cases must pass before a new version.
- [Claude Code skills](https://code.claude.com/docs/en/skills): unlisted tools can still be called.
- [Plugins reference](https://code.claude.com/docs/en/plugins-reference): the folder layout and `claude plugin validate`, which passed with warnings.
- [Context engineering](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents): recall falls as the context grows.

## Architecture

```mermaid
flowchart LR
  R[Recorded Claude run] --> A[FastAPI]
  B[Page] --> A
  A -->|replays tool calls| M[MCP server]
  A -->|person says yes| S[(Visitor's copy in memory)]
  M --> S
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML and JavaScript |
| Web | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Tools | Official MCP Python SDK 1.30.0 |
| Receipts and tests | Pillow (beforehand), pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/expense-claim-skill-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m claimweb
```

Open http://localhost:8080. For the plugin in Claude Code, copy `plugin/server/data/receipts` into an empty folder, and there run `claude --plugin-dir /path/to/plugin` with that environment active.

## Technical details

- **Privacy:** no sign-in, no model call, no key. Each browser has its own copy in memory.
- **Limits:** 57 MB of memory at peak after all 48 checks, measured. At most 300 visitor copies are kept.
- **Tests:** the button, versions, traps, refusals, schemas and counts.
- **Assumptions:** one policy, payment in US dollars, invented exchange rates.
- **Left out:** uploading receipts, editing instructions, sign-in, a live model.
- **Main choice:** recorded runs with live tools, not a live model call, so the counts are fixed and can be read.
- **Ten times the size:** a database, and a signed-in manager for the yes.
- **Data and law:** real claims hold personal data, so data protection and record keeping duties apply.
- **Weakest part:** rules and claims share one author, and the versions did not differ in mistakes.
