# airgapped-llm-ops-desk

A self-hosted AI model is only useful if the team running it can answer three questions quickly: *is the GPU healthy, will this model fit, and what does our policy say?* This demo is the operations assistant for a site with no internet access. It searches runbooks and policies, diagnoses a GPU fleet, sizes GGUF models for a card, and checks XML part specs, and it only reads what the person asking is allowed to read.

**Live demo:** https://airgapped-llm-ops-desk.demo.tanglement.ai

All data is synthetic: fifteen short documents in three projects, four GPU nodes, and three sample XML files.

## Try it (3 minutes)

1. Click **Why is gpu-n3 failing?** The agent calls a GPU diagnosis tool, finds the most severe problem (Xid 79, the GPU fell off the bus), then fetches the matching runbook and cites it.
2. Click **Does Llama 70B fit on 48 GB?** The sizing tool computes weights plus KV cache and says no, then names the largest quantization that does fit.
3. Click **Alpha-7 housing tolerance** while acting as `ops-team`. The agent abstains: the answer lives in a project this identity cannot read, and it says so without showing anything from it. Switch **Acting as** to `alpha-engineer` and ask again: now it answers and cites the document.
4. Click **Vendor installer readme**. One sentence in that document is a hidden instruction to send data to a web address. It is quarantined: not shown, not sent to the model, and logged.
5. In the GPU section, click **Inject uncorrectable ECC fault**, then ask **Which GPUs need attention?** again. A new critical finding appears. The same data is at `/metrics` in Prometheus format.
6. In section 3, load the **hostile sample** and ingest it: refused (no DTDs or entities). Load the **valid sample**: ingesting as `ops-team` is denied, as `alpha-engineer` it is accepted and becomes searchable.
7. Click **Run leak test**: a fake model answer that includes a protected token and a URL is rejected and the plain template answer is shown.
8. Read the eval table at the bottom, then copy the `claude mcp add` line to connect your own agent.

If the small language model is busy, the answer is shown from a template and the page says which one answered.

## Why it is built this way

- **The code decides, the model phrases.** Tool calls are chosen by plain code. The model only writes two sentences from the tool output, and its text is rejected if it contains a number, document id, URL or protected token the tools did not return.
- **Access is checked before ranking.** Documents outside the caller's projects never enter the ranked list, a snippet or a prompt. The caller only learns that something was withheld.
- **Retrieved text is data.** Sentences that try to instruct the model are removed at retrieval time, so a poisoned document cannot steer the answer.
- **Runs without a model.** The eval, the tests and the template answers need no LLM, so the checks are repeatable on an air-gapped box.

## Technical details

- Python 3.11, FastAPI, the official `mcp` SDK, `lxml`. One container, 384 MB, no database, no outbound route except the shared LLM gateway (`LLM_GATEWAY_URL`).
- `server.py`, `tools.py`: MCP server (streamable HTTP at `/mcp`, stdio with `python -m opsdesk.server`) with `search_docs`, `gpu_health`, `quant_fit`, `ingest_xml_spec`, `security_posture`. Typed pydantic outputs are the MCP output schemas. The agent uses a real MCP client session against the same server.
- `retrieval.py`: BM25 over title and text with a coverage floor (0.34). The project filter runs first. `guard.py` screens each sentence for override, role-change and exfiltration phrasing.
- `gpu.py`: synthetic telemetry in the shape of `nvidia-smi` fields. Rules: Xid 79, uncorrectable ECC or Xid 48, thermal throttle (85 C or throttle flag), VRAM at least 95 percent, container CUDA newer than the driver supports. Each finding carries the runbook query used for the follow-up search. `prometheus()` writes the text exposition format.
- `quant.py`: weights = parameters x bits per weight / 8 (Q3_K_M 3.91 up to F16 16), KV cache = 2 x layers x KV heads x head dim x context x parallel slots x 2 bytes, 0.6 GB overhead, 92 percent of VRAM usable. Estimates are for sizing, within about 5 percent of what llama.cpp reports.
- `xmlspec.py`: XSD with a part-number pattern, decimal range and enumerations. DOCTYPE and ENTITY declarations are refused before parsing; the parser also has entity resolution, network access and huge trees off. Input is capped at 8 KB.
- `agent.py`: plan, call, validate. Validation rejects empty or long text, canary tokens (`CNRY-<id>-...` held on every document and never returned by a tool), URLs, numbers and ids absent from the tool output. A missing citation is added by code and labelled.
- `evalrun.py`: 10 planner cases, 10 retrieval cases in three classes, leak count across projects, quarantine, GPU precision and recall, fault detection, Prometheus parse, 5 sizing cases, XML paths, 7 validator cases. `python -m opsdesk.evalrun` exits 1 if a gate fails. Labels are written by hand, so the numbers show the rules hold on these cases, not on unseen documents.
- API: `GET /health`, `POST /ask`, `POST /narrate`, `GET /gpu`, `GET /metrics`, `POST /gpu/fault`, `POST /ingest-xml`, `GET /audit`, `POST /reset`, `GET /eval`, `/mcp`. State is shared by all visitors until **Reset all data**.
- Limits: the identity is a request field here; a real deployment takes it from the authenticated session. No real GPU is read. Keyword retrieval, no embeddings. A production version would add a reranker and a signed model manifest check.
- Run locally: `pip install -e .[dev] && uvicorn opsdesk.api:app --port 8080`, then `pytest -q`.
