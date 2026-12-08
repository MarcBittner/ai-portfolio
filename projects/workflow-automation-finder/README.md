# workflow-automation-finder

Takes a customer's request and their recorded process log, finds the manual step that is
worth automating, builds the automation as a signed webhook handler plus an MCP tool,
checks it against the sender's recorded deliveries, and measures from the log whether the
fix paid off.

Live demo: DEPLOY-PENDING (see [Technical details](#technical-details) to run it).
Everything in it is synthetic: three made-up customers with generated logs and deliveries.

## What it shows

Three customers arrive with a request. For each one you can press through the same path:

1. **Analyze.** The process log says where the hours go. A step only counts as automatable when
   most cases end the same way *and* its input arrives as a webhook event. The biggest time sink
   in every customer is a judgement step, so a "most hours" pick gets it wrong. Tickets and
   call notes are searched for risks, and each risk shows the note it came from and who owns it.
2. **Generate.** The agent learns the field mapping and the signature scheme from the sender's
   documented example deliveries, and writes a FastAPI webhook handler and an MCP tool spec.
   The result is a draft. It is marked *ready* only when every recorded delivery, documented
   and captured in production, replays correctly.
3. **Diagnose failures.** One customer (the support desk) has an automation that quietly drops
   pages. The validator finds that the sender moved a field after the documentation was written,
   names the cause, patches the mapping so old and new payloads both work, and re-validates.
4. **Measure payoff.** Human hours per week before and after go-live, from the log. The broken
   integration shows up as manual rework, and the page says what the number would be once it
   is fixed.
5. **Eval.** Per-fault numbers for the diagnosis, ranking against a baseline, and risk retrieval.

Try it: open the page, leave the freight customer selected, press **Run everything**, then pick
the support desk and press **Diagnose failures**, then **Measure payoff**.

## Why it is built this way

- **Code decides, the model phrases.** Ranking, validation, diagnosis and payoff are plain tested
  code. A model (through a shared free gateway, when configured) only writes the closing
  summary (it arrives a few seconds after the computed one, which is already final), and any number in its text has to appear in the computed facts or the text is replaced
  by the computed summary. The page says which one you are reading.
- **The agent calls tools over real MCP.** The seven tools are an MCP server (stdio, streamable
  HTTP at `/mcp`, or in memory); the agent lists them and calls them through an MCP client.
  Connect your own client to the same endpoint.
- **A draft is not a deliverable.** Nothing is marked ready without a passing validation.

## Technical details

Run it:

```bash
./run.sh setup && ./run.sh serve     # http://127.0.0.1:8041, MCP at /mcp
./run.sh demo                        # the three engagements in the terminal, offline
./run.sh eval                        # eval with regression gate
./run.sh test
```

Container: `docker build -t waf . && docker run -p 8080:8080 waf`; serves on `$PORT`, health at
`GET /health`, about 100 MB of memory, no database, no GPU.

| Piece | Where |
|---|---|
| Synthetic customers, log generator, recorded deliveries | `src/waf/data.py` |
| Log mining: hours/week × outcome consistency, only if a webhook event carries the input | `mining.py` |
| Notes retrieval (hashed bag-of-words vectors, cosine) and risks with citations | `notes.py` |
| Mapping/signature synthesis from examples, validator, diagnosis and patch, handler template | `integration.py` |
| Before/after payoff | `payoff.py` |
| MCP tools (7) and server | `tools.py`, `server.py` |
| Agent loop, offline planner, model router (Ollama, Anthropic, OpenRouter) | `agent.py`, `planner.py`, `llm.py` |
| Gateway narration with number check | `narrate.py` |
| Eval and fault injection | `evalrun.py` |

Model use. By default the plan is made by the offline rule planner and the summary is a
template. With `LLM_GATEWAY_URL` set (the shared gateway in `projects/llm-gateway`), the summary
is written by the free model chain and labelled with the tier that answered. With
`ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY` or a local Ollama, the agent itself picks tools with
native tool calling; the tool arguments are still validated against each tool's JSON schema.

Eval (offline, `python -m waf.evalrun --gate`): candidate ranking is scored on three customers
against a "most hours" baseline; diagnosis is scored on faults injected into copies of the
recorded deliveries (renamed field, changed type, missing field, moved or invalid signature)
plus the one real captured drift; risks are scored against hand labels on the notes.
Limits: the data is synthetic and the faults are ones I wrote, so these numbers show the logic
works as designed, not how it would do on a real customer's traffic. The risk retrieval is
lexical, not semantic. The regression gate is in `GATE` in `evalrun.py`.

Safety: tool arguments are schema-validated, at most 8 tool calls per run, requests are
capped at 64 KB, webhook secrets are read from the environment by the generated handler and
masked out of task text and tool results.
