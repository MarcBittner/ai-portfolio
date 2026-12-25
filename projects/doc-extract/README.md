# Document field extraction

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://doc-extract.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Paste an invoice, a resume or a contact block, and this app pulls out the details as named fields.
It highlights values in your text and names the method for each. Fixed text rules find values,
and a language model can fill some of the gaps.

**Live demo: [doc-extract.demo.tanglement.ai](https://doc-extract.demo.tanglement.ai)**

The sample documents are invented.

![The invoice sample with its highlighted fields](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/doc-extract/docs/main.webp)

## Try it

1. Open the page for the first time. The invoice sample runs by itself, with highlights and a table.
2. Pick resume in the schema list, wait for the table, then press **Load sample**. The `years_experience` row takes digits from the phone number, which is wrong, with method pattern.
3. Pick contact, wait, and press **Load sample** to see an email, phone number, website and address.
4. Change the text in the Document box and press **Extract**.
5. Press **Copy** to take the found fields as JSON.

## What it does

| Part | What it does |
|---|---|
| Extraction console | Picks one of three field lists, the model provider and whether a model may fill gaps |
| Document | The text you paste or load |
| Provenance | That text with highlights; some can be skipped or shifted |
| Fields | A table of fields, with value, confidence and method for those found |
| JSON | JSON of the fields, using the converted value where there is one |

## How the AI is kept honest

- **The model only fills gaps.** Its values are used only for fields the rules left empty. Limit: a wrong value from the rules is not revisited.
- **Each value names its method.** It reads label, pattern or llm, with a confidence number. Limit: the number is a set rule, not measured accuracy.
- **Typed values get a format check.** Dates, money, numbers, emails, phones and links are marked valid or invalid. Limit: a valid format can still be the wrong value.
- **A model value is highlighted only if found.** The app looks for the same text in the document. Limit: a value that is not there is still listed.

![The resume sample with its wrong years value](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/doc-extract/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Text rules]
  A -.document and empty field names.-> M[Model provider]
  B -.document.-> O[Ollama on your machine]
  M --> A
  O --> B
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI with Pydantic, run by Uvicorn |
| Page | One HTML file with its script inline |
| Model access | Standard library calls from the server; the page can also call Ollama |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/doc-extract
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8003. To make a hosted model available, set `LLM_GATEWAY_URL` to a gateway that takes chat requests with no key, or set a provider key that `llm.py` reads.

## Technical details

- **Privacy:** your text goes to the app's server. With the model box ticked, which is the default, it can also go to a model provider or to Ollama on your machine.
- **Storage:** the app's code keeps no documents. The Settings panel saves its choices in your browser.
- **Labels:** a label is matched as plain text, so it can match inside a longer word.
- **Missing labels:** a typed field can take the first value of its type in the document, such as the invoice date for a due date.
- **Money:** some amounts are misread and still marked valid, such as $1284.50 read as $128.
- **Known fault:** the routing mode in Settings does not change where a run goes.
- **Size:** text is limited to 100,000 characters.
- **Failures:** a refused model connection leaves the rule results. Other faults and odd replies can fail the request.
