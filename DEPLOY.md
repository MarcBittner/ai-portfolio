# Deploy the persona-twin demo for free (public URL)

The `persona-twin` app runs **fully offline** by default — deterministic mock LLM + in-memory
vector store, a synthetic seed corpus self-ingested on startup (you can also ingest your own real
documents). So free hosting needs **no API
keys and costs nothing**. The Dockerfile serves the API + built UI on `$PORT`.

## Option A — Render (one click, recommended for a shareable link)
1. Go to https://render.com and sign in with GitHub.
2. **New → Blueprint** → pick `MarcBittner/ai-portfolio` → **Apply**.
   (Render reads `render.yaml` and builds `projects/persona-twin/Dockerfile`.)
3. You get a public URL like `https://persona-twin.demo.tanglement.ai`. Open `/` for the UI.
- Free tier sleeps after ~15 min idle; first hit after sleep cold-starts in ~30-60s. Fine for a demo link.

## Option B — Hugging Face Spaces (best venue for an AI demo; ~5 manual steps)
HF Spaces can't build from a repo subdir, so copy persona-twin into a Docker Space:
1. https://huggingface.co/new-space → **SDK: Docker → Blank** → create (e.g. `MarcBittner/persona-twin`).
2. `git clone https://huggingface.co/spaces/MarcBittner/persona-twin && cd persona-twin`
3. Copy everything from this repo's `projects/persona-twin/` into the Space dir (it includes the Dockerfile).
4. Prepend this YAML front-matter to the Space's `README.md`:
   ```
   ---
   title: Persona Twin
   emoji: 🧠
   sdk: docker
   app_port: 8080
   ---
   ```
5. `git add -A && git commit -m "persona-twin demo" && git push` → live at `https://huggingface.co/spaces/MarcBittner/persona-twin`.

## Notes
- **Never set real OpenAI/Anthropic/Mongo keys on a free public host.** Offline mode is the default — leave the providers off; the demo is fully functional without them.
- Memory: the app fits the 512 MB free tiers (small synthetic corpus, in-memory store).

## Oracle (always-on demo host)

Demos run on one Always-Free Arm box behind Caddy (automatic TLS), one container per demo, at `https://<name>.demo.tanglement.ai`. No cold start.

Deploy: `scripts/deploy-oracle.sh <project>` builds `projects/<project>` for arm64 in GitHub Actions (`oracle-image.yml`, image `ghcr.io/marcbittner/aip-<project>`), pulls it on the box, starts it and waits for `https://<name>.demo.tanglement.ai/health`. `--no-build` redeploys the last image.

Contract every demo follows:
- `projects/<name>/Dockerfile`, linux/arm64-buildable, non-root, listens on `$PORT` (set to 8080).
- `GET /health` returns 200.
- Read-only root filesystem (writes only to `/tmp`, 64 MB), no host mounts, all capabilities dropped. State lives in memory or is rebuilt on start.
- Memory and CPU per container come from `projects/<name>/oracle.conf` (`MEM`, `CPUS`, optional `HOSTNAME_`, `EXTRA_ENV`); default 256 MB / 0.5 CPU. The box has about 21 GB free, shared by all demos.
- LLM calls go to the shared gateway: `LLM_GATEWAY_URL` is set to `http://llm-gateway:8080` inside the demo network (see `projects/llm-gateway/INTEGRATION.md`). Do not put provider keys in a demo. Secrets for one demo go in `/opt/demos/env/<name>.env` on the box, never in the repo.

### CPU model lanes (llm-gateway fallback)

`scripts/oracle-llm.sh` recreates two llama.cpp servers on the `demos` network: `llm-fallback` (Qwen2.5-3B, 4 slots) and `llm-fallback-small` (Qwen2.5-1.5B, 4 slots). The gateway sends requests with `max_tokens <= 60` to the small lane and the rest to the 3B lane, caches every answer (persisted in the `demo-llm-gateway-data` volume), and replies HTTP 429 `Retry-After: 10` with `retryable: true` when a lane's queue is full. Model files live in `/opt/demos/models` (not in the repo).


### Gateway cache pre-warm

Every demo's guided "try this" requests are fixed, so their answers can be computed once and served from the
gateway cache (about 0.6 s instead of 10-60 s on the CPU lanes).

- `projects/llm-gateway/prewarm.jsonl` holds the recorded requests (messages, model, max_tokens).
- `scripts/prewarm.sh` replays them inside the gateway container; `scripts/deploy-oracle.sh` runs it after every deploy's health check. A cached request returns at once, so re-running is cheap.
- To refresh the file after a demo changes its prompts: recreate `demo-llm-gateway` with `-e RECORD_FILE=/data/requests.jsonl`, walk the demos (`scripts/ui-walk.py`, `scripts/prewarm-walk.py <url>`), copy `/data/requests.jsonl` over `prewarm.jsonl`, then drop the `RECORD_FILE` env again (it is opt-in and unbounded).
