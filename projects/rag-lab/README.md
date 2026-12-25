# RAG lab: measure document search quality

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rag-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that build question answering over their documents often guess which search setup is best.
This app runs many setups over the same documents and questions and ranks them by how high the
right document appears in the results.

**Live demo: [rag-lab.demo.tanglement.ai](https://rag-lab.demo.tanglement.ai)**

All documents and questions are invented.

![The leaderboard of search setups after a sweep](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rag-lab/docs/main.webp)

## Try it

1. Read the two finding tables at the top. Each compares search setups on the same questions.
2. Press **Run the default sweep**. It scores 24 setups and fills the leaderboard, sorted by MRR, which rewards a high place for the right document.
3. Press the first leaderboard row. The per-query drill-down lists each question and the first three documents it found.
4. Press a question. You see the retrieved passages with scores, and passages from the right documents marked "gold".
5. Press the **hit@1** column header to sort by it.

## What it does

| Part | What it does |
|---|---|
| Guided demo | Two stored findings and a button that runs the default sweep |
| Leaderboard | One row per setup: hit rates, MRR, nDCG, context precision, answer overlap, time and tokens |
| Quality vs latency | A chart of MRR against time per question |
| Engine diagnostics | The mode, the provider order, provider status and the embedder choices |
| Per-query drill-down | Each question's rank score, first three documents and top five passages |

## Why it is built this way

- **Scores come from labelled questions.** Each of the 42 questions names the document or documents that answer it. Limit: the 60 documents are short, written for this project and easy to match by words.
- **Retrieval scores repeat.** With the built-in embedder and no model reranker, the same seed and setup give the same quality scores. Limit: timings differ from run to run, and real embedding services may not repeat.
- **No judge without a model.** The offline run reports word overlap with a reference answer and no faithfulness score. Limit: word overlap does not show that an answer is right.
- **Stored findings are tested.** A test rebuilds the two findings and fails if the saved file differs. Limit: it covers the saved file, not the text of this page.

![One question with its retrieved passages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rag-lab/docs/after.webp)

On the default data, BM25 keyword search reaches an MRR of 0.965 against 0.690 for the hashed dense search, with recursive 32-word chunks. A word-matching rerank lifts the dense result to 0.904. These compare setups on this small set, not real embedding models.

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI]
  A --> C[Chunk the documents]
  C --> I[Index]
  I --> R[BM25, dense or hybrid search]
  R --> K[Optional rerank]
  K --> M[Metrics and leaderboard]
  A -.->|API option| L[Model judge or reranker]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI and Uvicorn |
| Search | BM25, hashed vectors and rank fusion, written here |
| Page | One HTML file with a script |
| Storage | In memory, with the corpus in text files |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. From this folder:

```bash
./run.sh setup
./run.sh test
./run.sh demo
./run.sh serve
```

Then open http://127.0.0.1:8016.

## Technical details

**Choices compared.** Chunkers are fixed, sentence and recursive. Search is BM25, dense or hybrid. Rerank is none, lexical or a model.

**Models.** The page's buttons do not ask for one. Through the API, a judge can grade up to 8 questions per setup, and a model reranker can be chosen. Ollama, a gateway or a keyed hosted service can supply it.

**Embedders.** If the `ollama` or `openrouter` service cannot be reached while an index is built, the built-in hashed vectors are used. The row's name still shows the choice you made.

**Limits.** One sweep holds at most 24 setups. There is no sign-in, no upload of your own documents and no saved history.

**Tests.** The pytest suite covers metrics, chunking, search, the API and bad input. The live checks run with `./run.sh smoke`.
