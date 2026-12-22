# Architecture

```
export (CSV, parquet) -> adapter.yaml -> ingest (DuckDB) -> train.jsonl | test.jsonl
train -> questions + rules (depth-3 tree)        no test rows in reach
test  -> gate (Wilson floor, baseline, drift)  -> map.json -> page, files, MCP
pairs: near-identical cases decided differently (LlamaIndex + bge-small on CPU)
ask:   LangGraph: propose (one Claude call: an answered question, or a new one) -> replay -> pause -> accept or reject
```

## Choices

| Choice | Why | Rejected |
|---|---|---|
| Depth-3 tree, leaf approves only at 90 % on train | A person can read it and argue with it | A classifier with a score threshold: higher recall, no rule to sign off |
| Questions and labels written once, committed | Scoring is free, repeatable and auditable; nothing on the page depends on a model being up | Labelling at request time |
| Wilson lower bound against a target and against approving everything | An average hides small samples; a rule that adds nothing should not look like an achievement | Accuracy alone |
| "Approve without review: no AI needed" is its own verdict | Passing on the approval share alone is not something an AI did | Counting it as "run alone" |
| `check_case` needs every answer the rule uses | Absent is not the same as "no" for a live request | Reading absent as "not stated", as scoring does |
| Approve is the only automatic action | A wrong approval costs money. A wrong denial costs care, and California reserves it for a licensed person | Two-sided automation |
| Verdict cut by sentence, blunt on purpose | Losing a fact costs coverage; keeping a judgement leaks the answer | Cutting at the first verdict phrase, which keeps "the patient met criteria" |
| Keyword rules for a visitor's file | No data leaves the server and no model cost | Model labelling of uploads |
| One process, artifacts built into the image | Starts in seconds, nothing to run beside it | A database service |

## What each library does

- **DuckDB** reads the CSV and parquet exports.
- **scikit-learn** fits the trees and the leak probe.
- **LangGraph** holds the ask loop and its pause for a person (`interrupt`, resumed by the visitor's decision).
- **LangChain** (`langchain-anthropic`) makes the one live call with a schema-bound answer.
- **LlamaIndex** with the Hugging Face model `BAAI/bge-small-en-v1.5` (ONNX, CPU, at image build) finds look-alike cases decided differently.
- **Anthropic SDK** is the provider switch (`LEEWAY_PROVIDER=anthropic|bedrock|vertex`). Bedrock and Vertex are untested: no cloud account was available.
- **MCP** server with three read-only tools. **FastAPI** serves it and the API. **React and TypeScript** for the page.

## Speed (measured in the image build, shared 28-thread machine)

- Rules and gate: 24 s California, 35 s New York.
- Look-alike search with embeddings: 266 s and 241 s. Done at build, not per request.
- Downloads at build: 85 MB and 403 MB, checksummed.

## Reliability

- A model error, timeout (45 s) or cap gives a stored real answer labelled with its date, or says plainly that there is none.
- Each visitor has their own session: accepted rules, paused runs and Reset touch nobody else. Sessions are held in memory, at most 500, and are lost on restart.
- Uploads: 5 MB, 20,000 rows, two at a time, never written to disk by the app.
- A changed source file fails the build on its checksum instead of changing results silently.

## Cost

- Building the California questions and labels took 8 calls to Sonnet and 161 to Haiku, run once on a subscription. No metered key.
- Live: one Opus call per "ask the expert", at most 60 a day and 10 an hour per visitor.
