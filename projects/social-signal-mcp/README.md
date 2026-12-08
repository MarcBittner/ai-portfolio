# social-signal-mcp

Social posts arrive in three different shapes. This service cleans them up, stores them once, and lets an AI agent ask questions about them through an MCP endpoint, so a marketing team can ask "what is happening with this brand today?" and get an answer that is checked against the data.

**Live demo:** https://social-signal-mcp.demo.tanglement.ai

All data is synthetic: three fictional brands, fourteen days of posts from three fictional platforms.

## Try it (3 minutes)

1. Click **What is happening with Quark Sneakers?** The agent calls two tools (a daily trend with spike detection, then a search for evidence posts) and answers. The trace shows each call, its arguments and its size in tokens.
2. Click **What is happening with Lumen Bikes today?** Nothing unusual yet.
3. In step 2, click **Replay burst**. 30 records arrive: 24 new posts, 2 replays and 4 broken records. The table shows what was accepted, skipped as duplicates and rejected, and why. Click it again: nothing new is accepted.
4. Ask the Lumen Bikes question again. Now a volume spike is flagged, with example post ids.
5. Click **Off-topic: the weather**. The agent calls no tool and says what it can answer.
6. Open the eval table at the bottom. Then copy the `claude mcp add` line to connect your own agent.

If the small language model is busy, the answer is shown from a template and the page says so.

## Why it is built this way

- **The code decides, the model phrases.** The question is turned into tool calls by plain code. The model only writes two sentences from the tool output, and the answer is rejected if it contains a number or post id that the tools did not return.
- **Tools made for agents.** Results are capped at 10 posts, text is clipped, every result says how fresh the data is (`as_of`), and inputs are validated, so a wrong call returns an error the agent can read.
- **Safe ingestion.** Each platform payload is checked, normalised to one schema, and written once (by id and by content). Bad records go to a dead-letter list with a reason. Author handles are hashed.

## Technical details

- Python 3.11, FastAPI, in-memory SQLite, the official `mcp` SDK. One container, 256 MB.
- `src/signalmcp/ingest.py`: per-platform field maps (`microblog`, `video`, `forum`), timestamp parsing to UTC, future-date and size checks, a small sentiment lexicon, hashtag extraction, brand detection.
- `store.py`: idempotent `INSERT OR IGNORE` on post id and on a content hash, batch cap of 500, dead letters (last 50).
- `tools.py`: `search_posts` (brand, keyword, platform, tone, window), `topic_trend` (daily volume and sentiment; a day is a spike when its z-score against all earlier days is at least 3 and it has at least 15 posts), `compare_brands`, `get_post`, `ingest_status`. Typed pydantic outputs become the MCP output schemas.
- `server.py`: the MCP server, streamable HTTP at `/mcp` (also stdio: `python -m signalmcp.server`). The agent uses a real MCP client session to call the same server.
- `agent.py`: plan, call, validate. The narration check extracts every number and `[post id]` from the model text and compares them with the tool output. Model text goes through the shared LLM gateway (`LLM_GATEWAY_URL`); the page shows the tier that answered.
- `evalrun.py`: 14 planner cases, spike precision and recall before and after the burst, 6 narration-validator cases. `python -m signalmcp.evalrun` exits 1 if a gate fails. All offline.
- API: `GET /health`, `POST /ingest`, `GET /ingest/stats`, `POST /ingest/burst`, `POST /reset`, `POST /ask`, `GET /eval`, `/mcp`. The store is shared by all visitors, so the burst changes what everyone sees until **Reset data** is clicked.
- Limits: in-process store, no authentication, no real platform connectors; a production version would put a queue in front of the writer and a durable database behind it.
- Run locally: `pip install -e .[dev] && uvicorn signalmcp.api:app --port 8080`, then `pytest -q`.
