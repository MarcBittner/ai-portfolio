# Three systems disagree about a customer. What now?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://next-step-despite-conflicting-records-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Starlette](https://img.shields.io/badge/Starlette-222222)](https://www.starlette.io/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![MCP](https://img.shields.io/badge/MCP-server-555555)](https://modelcontextprotocol.io/)

A seller has ten minutes before a call, and the sales records, the mailing tool and the recorded
calls say different things about the customer. This app gives one next step, a draft, and the
source of every fact in it.

**Live demo: [next-step-despite-conflicting-records-demo.tanglement.dev](https://next-step-despite-conflicting-records-demo.tanglement.dev)**

All firms, people, calls and figures are made up. No account is connected.

![One firm, what each of three systems says about it, and the next step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/next-step-despite-conflicting-records/docs/screenshot.png)

## Try it

1. Leave **The firm you call next** on Halvern Castings and press **Tell me the next step**. The step names the person the latest call names, and says who must not get the price.
2. Under **Facts in it**, press **1** or another number. A box shows the system, field, who entered it, when, and since when it is true.
3. Under **When the systems disagree, believe**, choose **Whatever was entered last**. A list loaded last night now wins, the step moves to the old contact, and the count over 120 firms changes.
4. Press **First let a new entry arrive**, then **Yes, prepare the task**. The yes is refused, the new fact is named and the step is worked out again. Press **Yes, prepare the task** twice: one task, shown as JSON, not sent.
5. Press **Reset sample data**. **Show me in 4 steps** walks the same path.

## What it does

| Part | What it does |
|---|---|
| Firm and three lines | What Salesforce (sales records), HubSpot (mail and web forms) and Gong (recorded calls) each hold |
| Next step | One of seven: call, mail, answer a question, wait, pass to the parent's owner, close, ask a person |
| Three choices | Believe Salesforce unless empty, the newest entry, or what is best proven |
| Draft and facts | A note or mail, with a numbered mark on each fact |
| Behind a click | Counts by kind of firm, the SQL and its rows, drafts the check holds back |

## How the AI is kept honest

- **Code picks the step.** A table of rules in `rules.py` is read from the top. The model only writes text.
- **The draft is checked word for word.** A name, date, number or product that no believed fact holds keeps the draft off the screen, with the reason. Asked to be persuasive, the model made up meeting times in the recorded examples, and all were held back.
- **A call counts only with its quote.** A Claude model read each call once. The quote must be found letter by letter in the lines of somebody from the customer. Our own seller's words prove nothing.
- **A no to mail beats every choice.** It stops mail until the same person says yes again. A test runs 120 firms under all three choices.
- **The agent cannot write.** It reads through an MCP server (Model Context Protocol, a standard way to give an AI tools) with two read tools and an output schema that the caller checks.

![The draft, the numbered facts and the record behind one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/next-step-despite-conflicting-records/docs/detail.png)

## The count

Each set has 120 made-up firms, 48 with a planted trap. The right step was written down before the rules existed. The calls of the second set use wording written apart from the rules, and the page shows that set.

| Believe | Right | Wrong | Left to a person |
|---|---|---|---|
| Salesforce unless empty | 89 | 31 | 0 |
| Newest entry | 103 | 17 | 0 |
| Best proven | 106 | 6 | 8 |

Best proven is not best everywhere. Where only a newer bought list knows the buyer changed, it is wrong 5 times of 5 and the newest entry is right. Where a colleague knows more than the last call, it asks a person and Salesforce is right. The cases are ours, so this proves the rules, not a real sales team.

## Who runs it this way

HubSpot offers two of these rules for its link to Salesforce, "Prefer Salesforce unless blank" and "Two-way": [map HubSpot properties to Salesforce fields](https://knowledge.hubspot.com/salesforce/map-hubspot-properties-to-salesforce-fields). The page did not open from the build machine; a web search showed the option names. HubSpot knows only its own data and Salesforce. This app applies the same rules to calls too.

Not checked against the vendor's pages, which did not open: Salesforce field names (`ContactHistory`, `OpportunityFieldHistory`, `IsConverted`, `Task`), HubSpot's `sourceType` values and the Gong call shape. The names of HubSpot's history entries match its own Python package.

## Architecture

```mermaid
flowchart LR
  B[Page] --> W[Starlette]
  W --> M[MCP server, read only]
  M --> S[believed.sql in DuckDB]
  E[Made-up exports and stored call readings] --> S
  M --> R[rules.py]
  W --> D[draft.py: write and check]
  D -. optional .-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript, no build step |
| API | Python 3.11, Starlette, Uvicorn |
| Data | SQL in DuckDB, in memory |
| Agent access | MCP Python package, jsonschema |
| AI | Recorded answers of a Claude model, or `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/next-step-despite-conflicting-records
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m nextstep
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no typed text, no file from a visitor. A random id keeps each visitor's new entry and tasks in memory.
- **Limits:** 2,000 bytes per request, 500 visitors held. The word check can refuse a harmless word and cannot judge a claim without a name or number.
- **Data:** `tools/make_data.py` makes both sets from fixed seeds. The app never reads the right steps.
- **Tests:** the three choices on six firms worked by hand, quotes, mail refusals, the draft check, the stale yes, two presses.
- **Assumption:** the day is fixed at December 14, 2026, so that stored drafts stay true.
- **Left out:** the whole path from first visit to renewal, lead scores and forecasts. One decision for one firm shows whether the data can be trusted.
- **Main choice:** rank claims fact by fact in one SQL file, not copy one system over another.
- **At ten times the size:** keep the claims in a warehouse table and rank only what changed.
- **Personal data:** all made up. With real data the exports would hold names, addresses and call words, and would need a legal basis, a deletion date and recording consent.
- **Mail law:** stopping at once is this app's own rule, stricter than [United States law](https://www.law.cornell.edu/uscode/text/15/7704), which allows 10 business days.
