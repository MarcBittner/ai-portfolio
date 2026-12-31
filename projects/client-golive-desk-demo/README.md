# Client go-live desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-golive-desk.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An insurer receives claim notices in many shapes. Before document reading goes live for
that client, the engineer setting it up needs to know what it gets right, what it misses
and whether a model made anything up.

**Live demo: [client-golive-desk.demo.tanglement.ai](https://client-golive-desk.demo.tanglement.ai)**

The client, people and documents are invented.

## Try it

Press **Guided tour**, or:

1. **Run the check.** The first setup holds: senders use labels it does not know.
2. **Add the labels found in the samples**, run again: it goes live.
3. In step 4 press **Load an answer with a made-up value**, then **Check the answer**. The changed amount is rejected.
4. **Write the handoff page** and download it.

## What it does

| Part | What it does |
|---|---|
| Fields | The labels each sender uses, edited per client |
| Score and decide | Every value with its source line, compared with answers checked by hand |
| Your own document | Reads pasted text and builds the model prompt from the same fields |
| Model answer check | Rejects a value whose quote is not a line of the document or does not hold it |
| Handoff page | Decision, setup, open items, reviewer steps and prompt in Markdown |

Go-live rule: at least 95% of required fields right, and no value that is wrong,
invented or unsupported.

## Limits

- The reader is fixed rules that look for `Label: value` lines. No model is called; paste a model's answer to check one.
- The quote check shows that a line holds the value, not that the line means that field.
- Nothing is stored, and there is no sign-in.

## Run

```bash
pip install -e ".[dev]" && pytest -q
PYTHONPATH=src uvicorn golive.api:app --port 8080
```
