# Job posts → company tech-stack graph

**Live demo: https://posting-stack-graph.demo.tanglement.ai**

Job posts say a lot about a company: what it runs, and whether it is starting a GenAI project or moving to the cloud. The text is noisy, though. "Go-to-market" is not the Go language, and "Postgres" and "PostgreSQL" are one thing. This app turns posts into a table a sales team could act on, and every number in it opens the sentences it came from.

All companies and posts are synthetic.

## Try it (about three minutes)

1. **Find accounts.** "GenAI initiative" is already selected. Click any technology count to read the source posts, with the matched words highlighted.
2. **Read one post.** Press *Extract*. Rules answer at once and show which look-alike phrases they rejected. A language model then reads the same post, and any claim without a real quote is dropped.
3. **Compare the queries.** Press *Run both queries* to see the raw join and the rollup return identical rows, with their query plans and timings.
4. **Break a source.** Pick *Page layout changed* or *Pagination loop*. The batch is held back and the alert says what to do next.

## Why it is built this way

- **Totals and evidence come from the same rows**, so a count can always be opened and checked.
- **Rules first, model second.** Rules are cheap enough for every post. The model's output is a proposal that code verifies against the text.
- **Aggregations are computed ahead of time**, and a test proves the rollup equals the raw query.
- **A bad batch never reaches users.** An alert that names the next step is worth more than a red light.

## Technical details

- Python 3.11, FastAPI, React 18 and TypeScript (type-checked and bundled with esbuild in the image build).
- Data: 30,000 generated posts from 120 invented companies, in SQLite built at image build time and opened read-only. SQLite keeps the demo to one small container; a production version would use PostgreSQL with the rollup as a materialized view.
- Extraction: `src/stackgraph/extract.py` (aliases, look-alike rules, project signals, quote verification).
- Queries: `src/stackgraph/queries.py`. Batch checks: `src/stackgraph/ingest.py`.
- The model is reached through an OpenAI-compatible gateway (`LLM_GATEWAY_URL`). Without it, the rule results still work and the page says so.

Run it:

```
docker build -t posting-stack-graph . && docker run -p 8080:8080 posting-stack-graph
```

Tests:

```
pip install -e '.[dev]' && ruff check src tests && pytest -q
```
