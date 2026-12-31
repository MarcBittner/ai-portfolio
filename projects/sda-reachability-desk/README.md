# SD-Access Reachability Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sda-reachability-desk.demo.tanglement.ai)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Why can one device not reach another on a Cisco SD-Access campus? Pick a ticket or any flow. The desk follows the packet
through authentication and group tag, the LISP control plane, the VXLAN underlay, the fusion firewall between virtual networks
and the group policy matrix, and stops where it is dropped, with the command you would run there.

- Five tickets, each with a different root cause.
- Rehearse a change before making it; a list of flows that must stay blocked is checked on every trace.
- After-action report with root cause, evidence, change and back out.

All devices, addresses, tickets and command output are made up. The fabric is a simplified simulation, not a Cisco product
or a real network: it connects to no device.

## Run

```
pip install -e '.[dev]'
uvicorn sdadesk.main:app --port 8080
pytest
```
