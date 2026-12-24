# Video processing and search lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://video-pipeline-search-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A team with a large video library pays for every processing step that has to be redone, and needs
answers that point back to the footage. This app compares two ways of recovering from failures,
then answers questions from the videos with the segment it used.

**Live demo: [video-pipeline-search-lab.demo.tanglement.ai](https://video-pipeline-search-lab.demo.tanglement.ai)**

The videos, both customers and the cluster are synthetic.

![Two recovery strategies compared on the same faults](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/video-pipeline-search-lab/docs/main.webp)

## Try it

1. Press **Run both recovery strategies**. Under **Comparison on identical faults**, per-stage checkpoints waste 3.6% of spend against 17.3% for retrying the whole video, at $0.373 against $0.429 per processed minute, as the simulation counts them.
2. Under **Ask the library**, press the first sample question, then **Ask**. You get an answer with a segment id and the segments behind it.
3. Press the last sample, then **Ask**. It asks the clinic library about a forklift, and you see that no answer is given and no model was called.
4. Read **Retrieval eval** at the bottom. Five ways of searching are scored on 24 labelled questions.

## What it does

| Part | What it does |
|---|---|
| Run both recovery strategies | Processes eight videos twice with the same fault settings; the corrupt one is dead-lettered |
| Comparison on identical faults | Cost, time, duplicate and dead-letter figures for each strategy, among others |
| Event log | Lists reclaims, failures, the dead-letter move and finished videos of the checkpoint run |
| Ask the library | Answers a question from one customer's segments, or shows the segments only |
| Retrieval eval | Scores keyword, vector, fused, re-ranked and hierarchical search |

## How the AI is kept honest

The model only phrases the answer. Code picks the evidence and checks the reply.

- **Weak evidence means no model call.** The app skips the model when fewer than 34% of the question's counted words match any one segment and no segment reaches a similarity of 0.30. Common words are not counted, and only words of five or more letters match by a similar beginning. Both tests must fail, so an off-topic question that shares a few words can still get an answer.
- **A reply must cite a retrieved segment.** It needs an id such as `[v01.1.1]` from the three retrieved, and at least half of its content words must be in that segment. Ids written another way are not checked as citations. The test counts words, so a reply that reuses them but reverses the meaning passes.
- **The app still answers without a model.** When the evidence is strong enough but there is no gateway, the call fails or the reply is rejected, it shows the top segment's own text, labelled "extractive fallback". That is a quote, which may not answer the question.
- **A question searches one customer's library.** Each customer has its own index. The customer is picked from a list with no sign-in, so this separates results and does not control access.

![A question refused before any model call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/video-pipeline-search-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| S[Go HTTP server]
  S --> P[Pipeline simulation]
  S --> I[One index per customer]
  I --> A[Answer checks]
  A -->|chat completions| G[Optional model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go, standard library |
| Page | One embedded HTML file |
| Search | BM25 and hashed character trigrams, built in memory |
| Model | chat completions over HTTP to a gateway, if one is set; the code names no model |
| Tests | Go `testing` |

## Run it

Needs Go 1.22 or later. Open http://localhost:8080 after the last command. Set `LLM_GATEWAY_URL` to use a model; the code adds no key and no model name to its requests.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/video-pipeline-search-lab
go test ./...
go run ./cmd/vidlab eval
go run ./cmd/vidlab
```

## Technical details

- **Privacy:** with a gateway set, a question that passes the evidence test is sent to it with up to three segments, and an `x-visitor-id` header taken from `x-forwarded-for` or the connection address.
- **Simulation:** a virtual clock with four CPU slots and two spot GPU slots. The idempotency key is modelled: with checkpoints, the re-run index write is counted as deduplicated. The corrupt upload is dead-lettered after three failed attempts.
- **Search:** BM25, vector similarity, reciprocal rank fusion, a re-ranker over the top 10, and a mode that picks two scenes first. The re-ranker uses the first-stage score, the question's words and word pairs in the segment and frame caption, and its words in the scene summary and title.
- **Eval:** questions written by hand over a library of 32 segments. It compares the stages and says little about real video.
- **Abstention:** on the built-in sets, 2 of 24 answerable questions are refused and 6 of 8 unanswerable ones.
- **Limits:** three questions are answered at once. Known fault: a question made only of common words, such as "what is it", leaves the page waiting.
- **Metrics:** `GET /metrics` serves cost, time, dead-letter and ranking figures as Prometheus text.
- **Not included:** video decoding, a vector database, a workflow engine or a cloud account.
