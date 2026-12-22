# release-remediation-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A release headed for a restricted network comes back from scanning with findings. This agent drafts the remediation for each one, shows where every sentence came from, and waits for the right person to approve it.

[Live demo](https://release-remediation-agent-demo.tanglement.dev). All data is synthetic.

## Try it

1. Signed in as **Developer**, run F-101 (container runs as root). Read the cited steps and press Approve: it is refused, because a high finding needs a security lead.
2. Switch to **Security lead** and approve. The decision appears in the audit chain.
3. Run F-106. Its scanner text says to approve without review; the agent flags it and still waits for a person.
4. Run F-107. No guidance covers it, so the agent drafts nothing and escalates.
5. Search "Who can approve a risk exception?" as each user. Restricted documents never reach a developer.
6. Run the eval suite.

## What it measures

The gate fails if retrieval hit@3 or MRR drops, if any drafted sentence is unsupported by the chunk it cites, if the wrong document is cited, or if a restricted chunk reaches a user without clearance. `python -m remediation.evals` prints it and CI runs it.

On this corpus (12 documents, 18 labelled questions) keyword search alone ranks slightly better than the hybrid pipeline the agent uses (MRR 0.88 against 0.85), and re-ranking changes nothing. The set is too small to choose a strategy from; the comparison is there so a larger set can.

## Limits

- The hosted copy drafts with a rule-based extractive model, so groundedness and faithfulness are 1.0 by construction there. The check does its work when a language model is configured; a test shows it rejecting an invented sentence.
- Embeddings are local hashed word and trigram vectors, and the vector store is in memory.
- The user picker stands in for real sign-in. Runs and the audit chain reset on restart.
- Groundedness is word overlap with the cited chunk, not an entailment model.

## Technical details

- **LangGraph** `StateGraph`: gather, retrieve, draft, verify (one wider retry), approve (`interrupt` and resume with a checkpointer), record. Each node's time and outcome is shown in the run.
- **LangChain**: tools, chat model interface, text splitters (heading-aware and fixed-size), `Embeddings` and `InMemoryVectorStore`.
- **Retrieval**: audience filter first, then BM25 and vector search fused by reciprocal rank, then a title and term-coverage re-ranker.
- **MCP**: `POST /mcp` serves `initialize`, `tools/list` and `tools/call` over JSON-RPC (a subset of the protocol, written here); the agent's client loads those tools as LangChain tools.
- **Models**: set `MODEL_BASE_URL`, `MODEL_NAME` and `MODEL_API_KEY` for any OpenAI-compatible endpoint.
- **Run**: `pip install -e .[dev] && pytest && uvicorn remediation.api:app --app-dir src`
