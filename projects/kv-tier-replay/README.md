# KV tier replay

Replays LLM requests against a block-level KV prefix cache held in GPU memory, host memory and
NVMe, and reports what each added tier does to time to first token.

**Live demo: [kv-tier-replay.demo.tanglement.ai](https://kv-tier-replay.demo.tanglement.ai)**

The requests, sizes and speeds are made up. It is a model of one serving node, not a measurement.

## Try it

Press **Take the tour**, or **Replay the requests**. Change the node's numbers, or paste your own
trace (`seconds,app,session,system_tokens,prompt_tokens`, test data only).

## What it models

- 512-token blocks, matched as one unbroken prefix; least recently used blocks move down a tier.
- A block is loaded only when reading it beats computing it (can be switched off).
- NVMe read straight to the GPU, or through a CPU copy.
- One prefill queue, and the KV transfer to a separate decode node over RDMA or TCP.

Left out: decode time, NVMe write cost, overlap of loading and computing, batching, several nodes.

## Run it

```bash
pip install -e ".[dev]" && pytest -q
PYTHONPATH=src uvicorn kvreplay.api:app --port 8080
```
