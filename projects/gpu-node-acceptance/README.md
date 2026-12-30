# gpu-node-acceptance

Live demo: https://gpu-node-acceptance.demo.tanglement.ai

Acceptance check for newly installed GPU nodes. Enter what was measured on each node; the service compares it with a test plan and returns pass or hold per node, the first thing to do about each fault, the command that shows it, and a handover report in Markdown.

A demo: the sample results are made up and the targets are examples. A real test plan takes its targets from the vendor reference and the site design. Nothing entered is stored.

## Checks

GPUs seen, NVLink links, PCIe generation and width, NCCL all-reduce bandwidth, fabric port speed and symbol errors, uncorrectable ECC errors, peak temperature, storage read throughput, DCGM diagnostic, driver and CUDA version alike across nodes; with RoCEv2 also MTU and priority flow control. A measurement that is missing holds the node.

## Run

```sh
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn gpu_accept.api:app --port 8080
.venv/bin/pytest -q
```

Python 3.11, FastAPI, one static page.
