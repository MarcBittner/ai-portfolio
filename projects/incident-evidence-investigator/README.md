# incident-evidence-investigator

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://incident-evidence-investigator-demo.tanglement.dev

![investigation screen with causal threads for an arc flash near miss](docs/screenshot.png)

After a near miss, a safety investigator has to read statements, logs, permits and old reports, and work out which protections failed and why. This demo does the first pass for them: it gathers the records, builds a timeline, lists each cause with the records behind it, and suggests a fix. The investigator accepts or rejects every cause. The incidents, sites and people are invented.

## Try it

1. The page opens on incident **INC-214**, an arc flash near miss. Read the four cards under **Causal threads and corrective actions**. One is marked **happened before**: the same failure was answered last year with a reminder email.
2. Click any record id, such as **E-04**, to jump to that record under **Evidence used in this run**.
3. Change **Retrieval** to **keyword** and press **Run investigation**. The **happened before** mark disappears, because plain word search does not find the old report. Change it back to **hybrid+graph**.
4. Tick **Draft statements with AI** and press **Run investigation**. It can take up to a minute. A draft that fails a check is shown as **AI draft rejected**, with the reason, and the plain statement is used instead.
5. Press **Accept** or **Reject** on every card, then **Submit review**. The report holds only the accepted causes; the rest are listed as open questions. **Run regression set**, at the bottom, compares the four retrieval modes.

## Why it is built this way

- The graph knows which protections a piece of equipment requires, and which old records concern them. Word similarity alone does not connect an old drawing error to a new arc flash.
- A model only words a statement. Code decides which causes exist, and checks that every draft cites records it was given, adds no figures and blames nobody.
- A cause seen in only one kind of record is marked **single source**, and the pipeline searches once more before showing it.
- The run stops and waits for a person. Nothing reaches the report without an accept.

## Technical details

- Python 3.11, FastAPI, one static page.
- LangGraph `StateGraph`: retrieve, then timeline, controls and history agents in parallel, causal analysis, an optional second search, drafting, quality gate, then an `interrupt` for review.
- Graph store: Kuzu, embedded, queried with Cypher (`graphstore.py`). It is built in memory at start.
- Retrieval: BM25, TF-IDF cosine over words and character trigrams, reciprocal rank fusion, then graph expansion. There is no embedding model.
- Every run records each step, its tool calls and its time.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint, one call per cause. Without it the rule-written statements stand.
- Tests: the Cypher queries, the review pause and report, gate traps, model outage and rejection, case scoping, and the labelled retrieval set.
- Limits: each record is tagged by hand with what it shows, so reading that out of raw documents is not included. The labels were written by the author, so the regression set catches breakage and does not measure accuracy on real incidents. The gate checks citations, figures and wording, not whether a sentence is true. No sign-in, and runs are lost on restart.

```sh
pip install -e . && uvicorn iei.api:app --port 8080
```
