# hoa-accounting-assistant

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://hoa-accounting-assistant.demo.tanglement.ai

![a drafted late fee waiting for approval, with its source](docs/screenshot.png)

Someone who manages a homeowners' association answers owners' questions and then does the bookkeeping that follows. This assistant answers from the ledger and the governing documents, shows where each figure came from, and drafts the charge for a person to approve. The association, owners, documents and money are invented.

## Try it
The data is shared by all visitors. To start clean, open **Approvals** and press **Reset demo**, then press **Ask**.

1. Press **How much is the late fee?** The answer cites the section of the rules it came from.
2. Press **Draft a late fee for unit 103**. It shows the balance, a draft waiting for approval and the source rows used.
3. Press **Approvals**, then **Approve**. Open **Data quality** to see unit 103's balance has gone up by the fee, once.
4. Press **Ask**, then **Draft a late fee for unit 104**. No draft is made: a bank deposit for that unit is not posted yet.
5. Press **Retrieval eval** to compare keyword, vector and combined search on ten questions.

## Why it is built this way
- **Nothing reaches the ledger until a person approves it,** because a wrong charge is hard to take back.
- **The ledger is the source of truth.** An unposted bank deposit blocks the action instead of being guessed into the balance.
- **The model may word an answer or pick a tool, not choose an action you did not ask for.** An answer with a figure or citation that is not in the facts is replaced by a rule-written one.
- **With no model available the whole flow still works,** and the page says which one answered.

## Technical details
- Python and FastAPI, with a React and TypeScript page built with Vite and served by the same container.
- Raw rows are validated and de-duplicated into one account per unit, each keeping its source row ids.
- Search is keyword (BM25), vector (small embeddings fitted on the documents, not a neural model) and a fusion of the two.
- The model is any OpenAI-style endpoint set by `LLM_GATEWAY_URL`.
- Tests cover the data cleaning, the search, the drafting rules and the page.
- Not included: sign-in, saved state. There are ten documents and ten test questions.

```sh
docker build -t hoa-accounting-assistant . && docker run -p 8080:8080 hoa-accounting-assistant
```
