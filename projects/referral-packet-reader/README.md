# Referral packet reader

Questions about a faxed referral packet, each answered with the line it came from, traced step by step, and checked against labelled questions. Both patients and every value are made up.

**Live demo:** https://referral-packet-reader.demo.tanglement.ai

## What it does

- Eight intake questions over two packets with OCR errors, a stale medication list and family history that is not the patient's own.
- Pipeline: index (OCR repair), retrieve, extract, verify, gate. An empty result widens the search once.
- The gate sends an answer to a clinician when no line supports it, another page says otherwise, or the search had to be widened.
- A trace of every step, with the lines each search returned and their scores.
- A check over 16 labelled questions that says whether each wrong answer was lost at retrieval or at extraction. Change the settings and compare.
- Optional: a model phrases the answer from the retrieved lines; a sentence that cites no line, or uses a word or number the cited lines lack, is held back.
- A page of your own can be added. Do not enter real patient information.

## Limits

- Retrieval is BM25 and character-trigram similarity, not a neural embedding model or a vector database.
- The pipeline is a small hand-written graph, not LangGraph, and the trace is shown on the page, not sent to Langfuse or LangSmith.
- The extraction rules and OCR repairs were written for these packets, so 16 of 16 says the pipeline is wired right, not how it would do on new documents.

## Run

```
pip install -e ".[dev]"
pytest
uvicorn refpack.api:app
```

Python 3.11, FastAPI. The model button needs `LLM_GATEWAY_URL` (an OpenAI-style endpoint); without it the rule answer stands.
