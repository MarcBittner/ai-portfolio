# selfhost-trace-stack-doctor

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Operating an LLM-trace platform means two jobs at once: keep the hosted service ahead of traffic, and help people who run the same stack on their own machines. This demo does both on invented data. Paste a self-hosted stack's compose file and logs, and it audits the file, patches it and re-checks the patch, works out which log errors the config actually explains, and plans the worker pool, storage, autoscaling and alerts for ten times the traffic. A language model only writes the reply to the user or the summary for the on-call lead; it never decides anything.

**Live:** https://selfhost-trace-stack-doctor.demo.tanglement.ai. Every deployment, number and log line is invented.

## Try it in three minutes

1. Press **1. Healthy node**. The audit finds nothing, the patch is the same file and the status is *ready*. The capacity table shows today against ten times.
2. Press **2. Events vanishing**. A team loses traces and their database keeps falling over. The audit finds the cause of the lost jobs (Redis allowed to evict keys), events not backed by object storage, database ports open to the world, no volumes, default secrets, unpinned images and more. The triage table matches each log line to a cause: two are **confirmed** by a finding in the file, and one (too many ClickHouse parts) is **unconfirmed** because nothing in the config explains it, so it gives you the query to run instead of guessing. The patched file ends as *needs-customer*: only they know their public URL. Edit the patched text (put `allkeys-lru` back) and press **Validate this text**: the verdict changes.
3. Press **3. Ten times next quarter**. The logs say the workers are at 91% CPU. The capacity model says 13 workers are needed at today's peak and 6 are running, so the cause is **confirmed by the model**, not by the log. The ten-times row shows workers, storage and monthly cost, with the autoscaling Terraform and the error-budget burn-rate alert JSON generated from the same numbers.
4. Press **Write** under any scenario: the text is labelled with the model tier that wrote it.

## Why it is built this way

- Code decides, the model narrates. Findings, the patch, the verdict and the capacity numbers come from tested functions. The model phrases computed facts, and its reply is shown only if every number in it appears in those facts; otherwise a template is shown and the label says so.
- A log line is a hypothesis. A cause is "confirmed" only when the config (or the capacity model) agrees. A line the config cannot explain stays "unconfirmed" and comes with the next diagnostic to run.
- The patch is checked on the text you can see: the file is dumped, parsed again and audited, and you can edit it and re-run the same audit.
- The capacity plan states its assumptions (events per worker, target utilisation, bytes per event, compression, retention, unit prices) next to the answer. Unit prices are illustrative, not a quote.
- The demo runs with no model at all. The tests never call one.

## Run it

```bash
cd projects/selfhost-trace-stack-doctor
pip install -e ".[dev]"
uvicorn stackdoctor.api:app --port 8050      # open http://127.0.0.1:8050
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written text.

## Technical details

- **Audit** (`engine.audit`). Ten rules over a parsed compose file: weak or literal secrets (a real encryption key must be 64 hex characters with some variety), localhost auth URL, missing event-upload bucket, queue store eviction policy other than `noeviction`, data-store ports published on all interfaces, no volume for ClickHouse or Postgres, no memory limit, unpinned image tag, no healthcheck on data stores, no worker. Service roles are inferred from the name and image.
- **Patch** (`engine.patch`, `engine.generate`). Applies every fix that does not need the user's input (environment references for secrets, `noeviction`, loopback port bindings, volumes, limits, pinned tags, healthchecks, upload bucket), dumps YAML, parses it again and audits it. `needs-customer` means only the public URL is left.
- **Triage** (`engine.triage`). Five log signatures (lost queue keys, ClickHouse memory limit, too many parts, saturated workers, bad encryption key). Each is joined with a finding or, for saturation, with the capacity model. No match gives `unconfirmed` and a ClickHouse query to run.
- **Capacity** (`engine.capacity`, `engine.artefacts`). Events per month to average and peak events per second, workers at 250 events/s each and 60% target utilisation, ClickHouse storage from bytes per event, compression and retention, cost from per-hour vCPU and GB prices (`math.fsum`). The 99.9% ingest objective gives a 43.2-minute monthly error budget and two burn-rate monitors (14.4x over 1 hour, 6x over 6 hours) as Datadog-style JSON, plus an ECS target-tracking autoscaling policy as Terraform. The checks confirm the JSON round-trips and max capacity is at least min.
- **Model path** (`llm.py`). One call per write-up to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 90, visitor id forwarded; tier and label are shown. Guided prompts are identical every time, so the gateway serves them from its cache (they are in `projects/llm-gateway/prewarm.jsonl`; a test checks they stay there). A gateway error, offline tier or ungrounded reply falls back to the template.
- **Limits.** No real Docker, ECS, ClickHouse or Datadog is contacted; the rules encode common self-hosting faults, they are not a complete lint, and the artefacts are not applied anywhere. The small CPU model can phrase things loosely, which is why its label is always shown.
- **Hosting.** One container, 192 MB, no database, state rebuilt on start. Python 3.11, FastAPI, PyYAML, one static page.
