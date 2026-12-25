# Data Exfiltration Lineage Demo

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-data-exfiltration-lineage-demo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security teams want to keep confidential data out of outside AI tools. A check that reads
only the text can miss a retyped customer list. This demo also looks at where the data
came from.

**Live demo: [ai-data-exfiltration-lineage-demo.demo.tanglement.ai](https://ai-data-exfiltration-lineage-demo.demo.tanglement.ai)**

The data is invented: 18 cases.

![The Walkthrough tab with a retyped customer list blocked by its origin](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-data-exfiltration-lineage-demo/docs/main.webp)

## Try it

1. The page opens on **Walkthrough**, with **Same customer list, retyped as a summary**. **Lineage-aware decision** says block. **Content-only control** says allow, because the rewritten text matches none of its patterns.
2. Choose **Press release text after the approved publish step**. The two sides now swap: lineage allows, content-only blocks.
3. Choose **Roadmap pasted by someone who gave notice last week**. The lineage side says block, raised from a warning by the risk signal. Select **Monitor first (typical POC start)**: the line under the decision now says it would block.
4. Open **Try your own** and press **Evaluate**. The preset customer list, copied into a consumer chat, is blocked. Set **Where the data came from** to "unknown (no trail)", leave the text as it is, and evaluate again: it is allowed, and the reason calls this a known gap.
5. Open **Scorecard**.

## Screens

| Screen | What it does |
|---|---|
| Walkthrough | A prepared case, with both decisions and the trail where there is one |
| Try your own | A case built from your choices and text |
| Scorecard | Both methods scored on labelled cases |
| Policy | Decisions by label level and destination |

## How the AI is kept honest

- **Code decides; the model words the explanation.** The server decides from labels, a policy table and a risk signal before it asks a model. With no model, a template explains it. Limit: a wrong label or table entry still gives a wrong decision.
- **The reply has to carry the right decision word.** The template replaces a reply that lacks the decided word ("block", "warn" or "allow") or contains one of the other two. Limit: this is a match on letters. For a blocked case, "This was not blocked." passes, and so does an invented customer count. A reply of an unexpected shape can fail the request.
- **Labels travel with the data.** Copy, summarize, rename and encode steps keep the source's labels. An approved redact step removes the customer-data and secrets labels, but the pasted text is still scanned. Limit: the steps are given as data, not observed. With no known source, there are no labels to carry.
- **Two exemptions let pasted text through.** They are an approved publish step and the registered test-fixture source. Limit: with either one, a pasted access key is allowed.
- **The scorecard shows the miss.** On 16 cases in scope, lineage gets 15 exactly right and allows one risky case, a photographed screen retyped by hand. The content-only check gets 4 exactly right. Limit: these cases were written for the demo, not sampled from real use.

![The Scorecard with both methods side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-data-exfiltration-lineage-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI] --> L[Source labels carried through steps]
  A --> C[Text patterns on pasted content]
  L --> P[Policy table and risk signal]
  C --> P
  P --> T[Template explanation]
  T -.->|if configured| M[Model gateway]
  M --> W[Decision word check]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with its own script |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Data | Python data in `data.py`; no database |
| Model | Optional chat gateway |
| Tests | pytest; Ruff for linting |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-data-exfiltration-lineage-demo
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m pytest -q
uvicorn exfil_lineage.api:app --port 8317
```

Then open http://localhost:8317. For an optional model, set `LLM_GATEWAY_URL` to the base address of a server that answers `/v1/chat/completions` with no API key and no model name in the request.

## Technical details

- **Privacy:** pasted text goes to this app's server. The model request holds the decision, the user's role, department and operating system, the labels, the destination and the reason, not the pasted text. A request header carries the visitor address, as read from the incoming request.
- **Text patterns:** access keys and similar secrets, dashed US social security numbers, some card numbers that pass a checksum, three or more email addresses, some finance and internal-document phrases, pay terms with an employee id, and several lines that look like code. Other wording or formats slip through.
- **Content-only control:** those patterns alone, with each destination treated as an unvetted AI website.
- **Policy:** consumer AI, AI extensions and outbound agent calls block high and critical labels and warn on medium. The company-approved workspace warns on secrets and allows the rest. A risk flag on the user turns a warning into a block.
- **Scope:** devices outside the Windows, macOS and Linux pilot groups are reported as out of scope, with no decision on the data.
- **Not included:** monitoring of real computers, sign-in, and storage of past decisions.
