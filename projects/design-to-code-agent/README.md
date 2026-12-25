# Design-to-Code Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://design-to-code.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A designer wants to change a web page without breaking the code engineers own. In this
app you describe the change in plain words, see the edits it proposes to the page's code, and
tick the ones to keep.

**Live demo: [design-to-code.demo.tanglement.ai](https://design-to-code.demo.tanglement.ai)**

The sample page, its plans and its prices are made up.

![Two proposed edits with a code diff and before and after previews](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-to-code-agent/docs/main.webp)

## Try it

1. In the planner list, choose **Planner: rules only (instant, offline)**.
2. Under **Try this**, press **Use this prompt** on "1. Edit". Two changes appear with a code diff and an after picture. Untick one, press **Apply ticked changes**, then **Undo last change**. The page is back as it was.
3. Press **Use this prompt** on "2. Add" to see a badge proposed for the Pro card, then press **Reject all**.
4. Press **Use this prompt** on "3. Blocked". The edit is blocked because engineering owns the pay button. Now press **Engineer**, type "Make the pay button secondary" into **Your request** and press **Ask the agent**. This one passes.
5. Open the **Audit log** tab, then the **Eval** tab and press **Run eval (rules)**.

## What it does

One screen. The planner is a language model or written rules, and the page says which answered.

| Part | What it does |
|---|---|
| Proposed changes | Each edit, with a tick box |
| Code diff | The proposed change to the source, line by line |
| Source | The page as it stands |
| Audit log | The latest 40 entries: proposals, decisions, undos and resets, each with a hash |
| Eval | Scores the planner on labelled prompts and says if it passes a fixed bar |


## How the AI is kept honest

- **The model proposes, code decides.** A reply is a short list of operations: set a property, set text, insert or remove. Each is checked for a known component and property, an allowed value and allowed nesting. A failed one is not applied. With the model, some kinds of failure are first sent back once for a new reply. The checks do not judge whether the edit is what you asked for.
- **The Designer seat is refused engineering's parts.** An edit proposed from that seat to a part owned by engineering, or inside one, is blocked. The limit: the seat is a switch anyone can flip, and **Undo last change** and **Reset sample** do not check it, so a designer can undo an engineer's edit. **Apply ticked changes** uses the seat that asked, and removing a part does not check what sits inside it.
- **Edits change a tree, not the text.** The source is parsed, edited by part id and printed again. It covers a small form of JSX: elements, text and plain values.
- **The log flags a plain edit to an entry.** The server checks a chain of hashes and the page shows the result. The hash has no key, so a redone hash, a deleted newest entry or a changed time can pass. The log lives in memory.
- **A failed model call can fall back to rules.** On the first call, an HTTP error or a refused connection hands the request to the rules planner, and the page says so. A dropped connection, empty content or an empty list of choices can make the request fail.

![A change to the pay button blocked because engineering owns it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/design-to-code-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Planner: rules or model]
  P -->|operations| V[Design system checks]
  P -.-> G[Model gateway]
  V --> W[(Versions and audit log in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | HTML, CSS and JavaScript files, no build step |
| AI | A `/v1/chat/completions` gateway set in `LLM_GATEWAY_URL`; the code names no model |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/design-to-code-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m design_to_code_agent.evaluate
export DESIGN_PLANNER=rules    # leave out to call the model gateway
uvicorn design_to_code_agent.api:app --port 8080
```

Then open port 8080.

## Technical details

- **What leaves the app:** with the model planner, your request, an outline of the page and the design rules go to a shared gateway, with your browser's random session id. A second try adds the rejected edits. `DESIGN_PLANNER=rules` stops requests from calling it, but the Eval tab's **Run guided prompts through the gateway model** button still does.
- **Limits:** a tree holds up to 120 parts when inserting, text up to 80 characters, a model reply up to 8 operations. Memory holds 300 sessions and is lost on restart.
- **Eval:** 29 labelled prompts in seven classes. The rules were written together with six of the classes, so those guard against regressions and do not measure quality. The paraphrase class came later, and the rules miss some of it.
- **Not included:** sign-in, shared editing, saving between restarts.
