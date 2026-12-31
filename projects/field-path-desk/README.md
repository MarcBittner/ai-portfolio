# Field path desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-path-desk.demo.tanglement.ai)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A tool for an engineer working on a customer's floor, where a training job reads its data too slowly. It reads what the node printed, finds the layer that holds the job back and writes what has to leave the room: a change script with its undo, a request for core engineering with an acceptance test, and a plain note for the customer's executive. It also says whether a hotfix build is safe to roll further.

**Live demo: [field-path-desk.demo.tanglement.ai](https://field-path-desk.demo.tanglement.ai)**

All cases, nodes and numbers are invented. The evidence is written in the format of the real commands.

## Try it

1. Press **Take the tour**, or pick a case and press **Diagnose**.
2. In case 1, change `nconnect=1` to `nconnect=16` and diagnose again: the order of changes gets shorter.
3. In case 2, set `out_of_sequence` to `0`: the tool then says the slow read is not explained and blames nobody.
4. Press **Compare builds**, then edit the small-file runs of the hotfix.

## How it decides

| Layer | Ceiling |
|---|---|
| Bytes in flight | jobs x read-ahead (or block x queue depth for direct reads) / (round trip + service time) |
| Sockets | a fixed figure when the card sits on another NUMA node than the job |
| TCP connections | `nconnect` x a per-connection figure |
| RDMA resends | link rate x (1 - p) / (1 - p + p x window), p = out-of-order share |
| Link | line rate less packet headers at the set MTU |

The lowest ceiling decides. A measured read under 70 % of it is reported as not explained. A lost large packet on the path comes before any tuning. A build is held when a test is worse by more than its run-to-run spread, or has fewer than three runs.

## Limits

- The per-connection, cross-socket, service-time and resend-window figures are assumed, not measured. They stand at the top of `engine.py`.
- One NFS mount and one fio read per case. Writes and metadata are only in the build comparison.
- The script is a draft to read before running. The tool changes nothing on any machine.
- Nothing you paste is stored.

## Run it

```sh
pip install -e ".[dev]"
pytest -q
uvicorn fieldpath.main:app --app-dir src
```
