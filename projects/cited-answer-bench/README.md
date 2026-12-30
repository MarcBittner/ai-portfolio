# Cited answer bench

A small search agent answers questions about invented crypto tokens with sentences it can point to,
and a test bench shows whether the search still finds the right source after the documents change.
All tokens, documents and prices are made up.

**Live demo: [cited-answer-bench.demo.tanglement.ai](https://cited-answer-bench.demo.tanglement.ai)**

## What a visitor can do
- Ask a question and see the plan, each search, and the rewrite when the first search finds too little.
- Open the cited passage with the quoted sentence marked. A question no document covers gets no answer.
- Run 32 test questions and compare keyword, vector and hybrid search.
- Add the second batch of documents or change the chunk size, and see the drift alarm and what broke.
- Follow a four step tour.

## How it works
BM25 and a hashed character trigram vector are ranked separately and joined by reciprocal rank fusion.
The agent is a rule planner over two tools (document search and a market table), and code checks each
quote against its chunk. The test questions are written from the documents' facts, once in their wording
and once in a user's words.

## Limits
No language model and no learned embeddings; the index is held in memory, not in a search server.
The corpus is small, so one question moves a score by 3 points.

## Stack
Python 3.11, FastAPI, plain JavaScript. No keys.

## Run
```
pip install -e '.[dev]'
pytest && ruff check .
uvicorn citedbench.api:app --port 8080
```
