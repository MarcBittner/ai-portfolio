# hoa-accounting-assistant

A community association (HOA) manager spends the day on two things: answering owners and boards, and doing the accounting step that follows. This answers from the unit ledger and the governing documents, shows where each figure came from, and drafts the charge or payment plan. Nothing reaches the ledger until a person approves it.

The association, its owners, documents and money are made up.

## Try this (about three minutes)

1. Press **How much is the late fee?** The answer cites the section it came from.
2. Press **What does unit 103 owe?** Open the lineage line and the trace.
3. Press **Draft a late fee for unit 103**, open **Approvals**, approve it, then look at the balance under **Data quality**. It moves once.
4. Press **Draft a late fee for unit 104**. It is refused: the bank shows a deposit that is not posted yet, and the bank feed is stale.
5. Switch off **Draft actions** or **Language model** and ask again.
6. **Data quality** shows the rows that were rejected and why. **Retrieval eval** scores keyword, vector and hybrid search side by side.

## Why it is built this way

- The ledger is the source of truth. A bank deposit that is not posted blocks an action instead of being guessed into the balance.
- The model may word an answer or pick a tool. It cannot choose an action you did not ask for, and an answer with a figure or citation that is not in the facts is replaced by a rule-written one, labelled as such.
- With no model available the whole flow still works, and the page says which one answered.

## Technical details

- **Backend:** Python, FastAPI. **Frontend:** React and TypeScript, built with Vite, served by the same container.
- **Data:** raw rows (bronze) are validated and de-duplicated (silver) into one account per unit (gold), each keeping its source row ids.
- **Retrieval:** BM25; vector search over small LSA embeddings (truncated SVD of character n-gram TF-IDF, fitted on the documents, not a neural embedding model); and reciprocal-rank fusion of the two.
- **Model:** an OpenAI-style gateway set by `LLM_GATEWAY_URL`.
- **Limits:** state is in memory and shared by all visitors; there is no sign-in; ten documents and ten eval questions.

```bash
pip install -e '.[dev]' && pytest -q
cd web && npm ci && npm test && npm run build && cd ..
LLM_GATEWAY_URL= uvicorn hoa.app:app --port 8080
```
