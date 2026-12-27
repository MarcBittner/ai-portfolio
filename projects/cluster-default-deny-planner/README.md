# Cluster default deny planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cluster-default-deny-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Security standards ask for host firewalls that refuse whatever is not listed. On a Slurm research
cluster that can hang jobs, because `srun` and Open MPI pick their ports by themselves. This app reads
the cluster's own files, shows what a draft would break, writes rules that fit, and says when each host
can take them without cutting a running job.

**Live demo: [cluster-default-deny-planner-demo.tanglement.dev](https://cluster-default-deny-planner-demo.tanglement.dev)**

The sample cluster, its hosts and its jobs are invented.

![The sample draft would hang srun and Open MPI](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-default-deny-planner/docs/screenshot.png)

## Try it

1. Read the first line: the sample rules would hang srun and Open MPI. Press **Show the rule** on the first row. The draft opens ports 60001-60400, but `slurm.conf` sets no `SrunPortRange`, so 400 of 28,232 ports are open.
2. Press **Write rules that fit**. You get port ranges and a rule file for each kind of host. The 21 needs get through and no other TCP or UDP connection does.
3. Press **Switch every host now**. 4 of 6 running jobs can hang, because they took their ports before the change.
4. Press **Switch with a bridge**. No job hangs, and the table says when each host can load its final rules. **Copy the order of work** gives you the steps as text.
5. Open **Your files**, change a line or upload your own file, and press **Check these files**. **Reset sample data** brings the sample back.

## What it does

| Part | What it does |
|---|---|
| What the draft stops | Connections that Slurm, Open MPI and your services need, with the line that stops each one |
| What it leaves open for no reason | Accepting rules that let in more than the files ask for |
| Rules that fit | Port ranges, and one nftables file for each group of hosts |
| When may each host switch | Jobs that a switch would cut, and a time for each host |

## Why it is built this way

- **The needs come from the cluster's files.** The inventory, `slurm.conf`, the Open MPI defaults and a list of other services say who has to reach whom. A service on no list counts as an open port, not as a need.
- **It follows address and port ranges, not samples.** Each rule splits the traffic into the part it matches and the rest, so one closed port in 28,232 is found. This covers new IPv4 connections against input rules.
- **It refuses what it does not understand.** A rule outside the part of nftables it reads is named by line, and the file is not judged. Interfaces, sets, jumps and negation are read; packet marks and source ports are not.
- **The Linux kernel checked the reading.** `tests/kernel_check.py` loads random rule files with `nft`, sends packets and compares. The 2,100 files and 315,000 packets of three runs gave no difference. They were UDP packets.
- **A real Slurm cluster checked the plan.** On four small hosts the draft hung `srun` and `mpirun`. Loading the final rules hung a running `srun` and an MPI job that had not sent its first message, and the bridge let both end. [The log is here](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/cluster-default-deny-planner/lab/results.md). It had no GPUs or fast fabric.

![No job hangs, and each host has a time for its final rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cluster-default-deny-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[React page] -->|files as text| A[FastAPI]
  A --> R[Readers: inventory, slurm.conf, Open MPI, jobs, nftables]
  R --> N[List of needs]
  N --> C[Check of the draft]
  N --> W[Writer of ranges and rules]
  W -->|same check again| C
  W --> O[Rollout with bridge]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Page | TypeScript, React 19, Vite |
| Tests | pytest, Vitest, and a comparison with the kernel |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/cluster-default-deny-planner
cd web
npm ci
npm run build
cd ..
pip install -e ".[dev]"
uvicorn defaultdeny.main:app --port 8080
```

## Technical details

- **Privacy.** The server keeps no file you send. The browser tab holds your files until you close it.
- **Limits.** Up to 400 hosts, 400 running jobs, 600 rules in a file and 400 KB together. IPv6 and output rules are not checked, and RDMA traffic does not pass the host firewall.
- **Port ranges.** Linux hands out ports 32768 to 60999 by default, and the app assumes that. It proposes ranges from 61001 up.
- **PMIx.** With `MpiDefault=pmix`, `slurmstepd` takes a port that `SrunPortRange` does not cover. The written rules keep 32768 to 60999 open between compute nodes for it. If only some users pass `--mpi=pmix`, list it in `services.csv`.
- **Times.** A bridge ends at the time limit in the `squeue` output. A job may end sooner, or its limit may be extended. `squeue` does not show which jobs are older than a port range you already set.
- **Loading.** The written files begin with `flush ruleset`, which also removes rules of other programs on the host. This app loads nothing.
- **Tests.** `pytest` covers the sample worked out by hand, damaged files and two visitors at once. The kernel test is skipped without root and `nft`. `lab/real_cluster.py` needs Slurm, munge and Open MPI installed.
