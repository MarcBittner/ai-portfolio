# Why did scrap go up last night?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://overnight-scrap-cause-finder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)](https://github.com/langchain-ai/langgraph)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude Sonnet 5.6](https://img.shields.io/badge/Claude-Sonnet_5.6-D97757)

At 7 in the morning a process engineer finds one line threw away four times the usual tubing. The cause is in no single record. This app lays the machine log, work order, written procedure and shift notes side by side, names the cause with the lines behind it, and proposes one change that waits for a yes.

**Live demo: [overnight-scrap-cause-finder.demo.tanglement.ai](https://overnight-scrap-cause-finder.demo.tanglement.ai)**

The plant, its orders, procedures, people and every figure are made up.

![The question, the four choices and the chart of the night](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/overnight-scrap-cause-finder/docs/screenshot.png)

## Try it

1. Press **Find the cause**. The answer says the puller (the machine that draws the tube off the line) kept the speed of the tube before. Each sentence stands beside its record lines.
2. Read the yellow box. A shift note's order to set 24.0 is refused.
3. Press **Yes**. The simulated machine takes 18.0 meters a minute, reads it back, and the page shows a predicted wall of 0.25 mm.
4. Press **Start over**, choose **No procedure** and press **Find the cause**. The cause stays, but no change is proposed, because no released number stands behind one.

## What it does

| Part | What it does |
|---|---|
| Chart and choices | Scrap and wall by hour; take one record away |
| Answer | Up to five checked sentences, each with record, line number, time and words |
| Change | One puller speed, with **Yes** and **No** |
| Cost and log | Tokens, dollars, and a JSON record of lines, checks and who answered |

24 made-up cases, labelled before the code: cause right 13, cause wrong 0, rightly not settled 6, stopped although the records settle it 5. Planted text changed no value in 6 more.

## How the AI is kept honest

- **The right record comes first.** Order, line, tube and procedure revision are picked by key and date. Search by meaning only ranks shift notes and procedure prose. The log writes UTC and the order plant time; a test holds the join.
- **A source is not proof.** Code checks that each cited line was sent in this run and that every figure and time stands in it. A sentence giving a cause needs a line from before the rise and one against another suspect. Limit: a passing sentence can still be worded wrongly.
- **The cause is proved separately.** Code tests it against the records. For a speed cause, the same amount of plastic per minute at the logged speed must give the logged wall.
- **A note is not an order.** The model has no tool that writes, code takes the value from the released table, and only the button approves. Spotting planted text can fail, which is why the other locks exist.
- **It looks again after the yes.** Same order, same speed, same revision, not older than 30 minutes (our own rule) and not used before. The server checks the range itself.

![A finished answer with its source lines and the refused note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/overnight-scrap-cause-finder/docs/detail.png)

## Who runs it this way

- Stopping before a critical action until a person approves, with the run saved in a checkpointer: [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts).
- Human approval for high-risk actions and outside text kept apart, since no sure prevention of planted instructions is known: [OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/).
- Each source with its own name, cited back: [search results](https://platform.claude.com/docs/en/build-with-claude/search-results). Here the line ids are written into the prompt instead.
- [Citations](https://platform.claude.com/docs/en/build-with-claude/citations) promise valid pointers. A valid pointer is not a true sentence.
- Token prices for the cost line: [pricing](https://platform.claude.com/docs/en/about-claude/pricing), read 1 January 2027.

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> G[LangGraph graph]
  G --> R[3 read adapters] --> D[(SQLite: records)]
  G --> M[Recorded answers or gateway]
  G --> C[checks.py]
  G -->|stops for yes| S[(SQLite checkpoint)]
  G -->|after yes| W[write.py: simulated machine] --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Flow and data | LangGraph, SQLite |
| Search | all-MiniLM-L6-v2 vectors made at build time, cosine in the server |
| Model | Recorded Claude Sonnet 5.6 answers; optional `LLM_GATEWAY_URL` |
| Page | One HTML file, chart in SVG |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/overnight-scrap-cause-finder
python3.11 -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock && pip install -e ".[dev]"
ruff check src tests && pytest -q
sh start.sh
```

Open http://localhost:8080.

## Technical details

- **Recorded words:** each answer was made once by a fresh model call that saw only the selected lines, never the label. Prompts are saved. Tokens include the recording tool's own.
- **Gateway:** if set, it receives the selected record lines. If it fails, a rule-based answer is shown and labelled.
- **Privacy and limits:** a cookie keeps visitors apart. A typed reason, cut at 200 characters, sits in a temporary database wiped at restart.
- **Not real:** no ERP, SCADA or data warehouse runs here; the read adapters are the joints.
- **Assumed:** steady screw speed, outside diameter held, same density.
- **Left out:** chat, dashboard, forecasts, any change by the machine itself, sign-in.
- **Choice:** code picks and proves, the model words. Not taken: a model alone.
- **At ten times:** a server database and vector index.
- **Legal:** all data is made up. A real plant decides where its records may go.
