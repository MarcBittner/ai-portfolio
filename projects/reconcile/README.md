# Change Order Price Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://reconcile.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A builder sends a bill for extra work, and someone has to check each line against the agreed
contract price. This app reads the lines, marks the ones priced too high, adds up the money
you could claim back, and lists what a person should look at.

**Live demo: [reconcile.demo.tanglement.ai](https://reconcile.demo.tanglement.ai)**

All projects, firms, prices and rates are invented.

![An overcharged change order with flagged lines and the recoverable total](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reconcile/docs/main.webp)

## Try it

1. Press **Overcharged change order**. The sample loads and is checked. **Lines over** shows 3 and **Recoverable** shows $45,400.00.
2. Read the **Line items** table. Each line shows the billed price, the benchmark, the difference and a verdict.
3. Scroll to **Human-review queue · money-path first**. The largest amount is at the top, with the reason.
4. Press **Ambiguous change order**. One listed line has no contract or market price, so its verdict reads "unknown" and it joins the queue.
5. Pick a sample, press **Load sample**, change a price in the text box and press **Analyze →**.

## What it does

| Part | What it does |
|---|---|
| Document box | Takes a pasted bill or one of three bundled samples |
| Summary cards | Document total, lines over, recoverable money, lines that need review |
| Line items | One row per line with benchmark, difference, confidence and verdict |
| Review queue | Flagged lines, sorted by recoverable money |
| Extraction score | The pill at the top scores the table reader on the three samples |
| Configuration | Theme, and an optional model for reading the lines |

## How the AI is kept honest

On a first visit the page uses no model: a fixed pattern reads lines laid out like those in the
samples. Turning on **Use LLM extraction** lets a model read the lines instead.

- **The model reads lines, code judges prices.** Verdicts and the claim-back figure come from the contract and market tables. The limit: the model supplies the code, quantity, price and total, and nothing checks them against the document.
- **The claim-back figure is conservative.** It counts only the price above the higher of the contract price and the market high. A line can read "over" with a smaller figure than its difference from contract.
- **An unknown code goes to a person.** A line whose code is in neither table gets the verdict unknown and joins the review queue. The limit: it gets no claim-back figure, however high its price.

![The review queue with the reason for each flagged line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reconcile/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI service]
  A --> P[Pattern reader]
  A -->|Use LLM extraction| M[Model provider]
  P --> V[Price check against contract and market tables]
  M --> V
  V --> Q[Review queue]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic |
| Page | One static HTML file with its own script |
| Data | Contract, market rates and samples written in the source |
| Model | Optional: Ollama, Anthropic, OpenAI, OpenRouter or a configured gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/reconcile
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8009
```

## Technical details

- **Price rules:** a line is over when its unit price is above the market high, or more than 10% above the contract price. A line with a code in neither table is unknown. Lines of $1,000 or more in recoverable money are reviewed.
- **Privacy:** the service keeps no database. With **Use LLM extraction** on, the document text goes to each model service that is tried, which can include outside services.
- **Input limit:** pasted text is capped at 100,000 characters.
- **Data:** the three samples and both price tables are fixed in the source. The extraction score covers only those samples, and only the pattern reader.
- **Not checked:** units are not compared, so a price per each is judged against a price per cubic yard. The total printed on the bill is not compared with the sum of the lines. A line written as a sentence is skipped by the pattern reader, as one in the ambiguous sample shows.
