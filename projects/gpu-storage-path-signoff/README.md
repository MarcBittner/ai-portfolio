# GPU storage path sign-off

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gpu-storage-path-signoff-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Ansible](https://img.shields.io/badge/Ansible-EE0000?logo=ansible&logoColor=white)](https://docs.ansible.com/)

A storage, a server, a network and a Linux partner promise one speed for a joint AI design. In the lab the GPUs read far slower, and each partner says their part is fine. This app reads the node and its switch, finds the layer that holds the GPUs back, and says which partner moves first.

**Live demo: [gpu-storage-path-signoff-demo.tanglement.dev](https://gpu-storage-path-signoff-demo.tanglement.dev)**

The node, the partners and all results are invented. The captures are written in the format of the real commands.

![A run that must not be signed, with the slow layer of each GPU marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-storage-path-signoff/docs/screenshot.png)

## Try it

1. Open **Run 1**. The slowest GPU reads 8.12 of 22 GB/s. The red cells show why, the amber cells show faults hidden behind them.
2. Tick the fixes under **Who fixes what, in this order** from the top. Each one lifts the ceiling to the next slow layer. The small packet size of `mlx5_1` is listed under **True, but leave it at this promise**.
3. Open **Run 2**. The fixes were made, yet four GPUs are slow again. The change log marks `acs` as **lost at reboot**. The tab **Ansible playbook** holds a unit that sets it at each boot.
4. Open **Run 3** and press **Sign the design**. The sheet lists versions, results and the one known exception.
5. Set **Promise per GPU** to `23`. The small packets now matter and the signature no longer fits. At `24` no fix is enough.

## What it does

| Part | What it does |
|---|---|
| Where the bytes slow down | The share of each layer for each GPU, next to the measured read |
| Who fixes what, in this order | The needed fixes, their owner, their proof, and what each buys alone |
| What still stands between this run and a signature | Five checks, and the change log compared with the last boot |
| One message per partner | A note with that partner's work and the capture lines that prove it |
| Files that make the fixes stay | An Ansible playbook, a SONiC patch and a kubelet setting |
| The evidence, yours to change | Paste, upload or edit a capture and the design, or take the collector script |

## Why it is built this way

- **A ceiling comes from arithmetic you can redo.** PCIe speed and width, packet headers and packet loss give GB/s per layer, and GPUs share a layer equally. The limit: three limits that no command prints are typed in from your own lab, and the loss formula is the go-back-N textbook estimate.
- **The plan holds only needed fixes.** The app takes fixes out again as long as the promise still holds, starting with the slowest partner. The limit: it relies on the share of the ceiling a healthy run reaches, 96% in the sample.
- **Missing evidence is a gap, not a pass.** Without root, `lspci` hides the switch settings, and the app then says so and refuses to sign. The limit: it cannot tell an edited capture from a true one.
- **A result nobody can explain blames nobody.** A read below 85% of its ceiling, or above 102%, blocks the signature and names no partner. The limit: a wrong lab limit can cause the same message.
- **A fix counts after a boot.** Each line of the change log is compared with the boot time and with the fault itself. The limit: it sees only changes that were logged.

![Run 2, where one fix was lost at the reboot](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gpu-storage-path-signoff/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[collect.sh on the node] --> P[React page]
  P --> A[FastAPI]
  A --> R[parse.py: command output]
  R --> U[rules.py: ceilings and plan]
  U --> T[report.py: checks, messages, sheet]
  U --> F[fixes.py: playbook and patches]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| API and rules | Python 3.11, FastAPI, Pydantic, PyYAML |
| Collector | Bash |
| Tests | pytest, Vitest, ruff, and `ansible-playbook` for the syntax of each playbook |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/gpu-storage-path-signoff
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn pathdesk.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server keeps no capture and has no database. Your edits stay in the browser tab.
- **Input:** one node with up to 16 GPUs and 2 MB of text. Names from a capture must match a strict pattern before they enter a generated file.
- **Reads:** `nvidia-smi`, `lspci`, `ibv_devinfo`, `mlnx_qos`, `lsmod`, `gdscheck`, `gdsio`, RDMA counters, the kubelet's live settings and a SONiC `config_db.json`. RoCE and InfiniBand both work. Other switch systems are not read.
- **Generated files:** the tests apply the switch patch to the sample and check that the fault is gone. The playbook gets a syntax check only. It has not run on a GPU node.
- **Not included:** GPU-to-GPU traffic, latency, several nodes at once, the switch's own MTU, uplinks inside the PCIe tree, sign-in, and a check of the signature by a third party.
