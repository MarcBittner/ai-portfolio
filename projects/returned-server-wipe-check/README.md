# Is a returned server safe to rent again?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://returned-server-wipe-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A business that rents out computers gets one back from a customer. The next customer must not be able to read the last one's files. This page wipes the disks, checks that they are really empty, and says ready to rent or kept back.

**Live demo: [returned-server-wipe-check-demo.tanglement.dev](https://returned-server-wipe-check-demo.tanglement.dev)**

The servers, customers, serial numbers and files are made up. One disk has a fault put in on purpose.

![A returned server kept back because one disk still holds old data](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/returned-server-wipe-check/docs/screenshot.png)

## Try it

1. Leave **Server 2** picked and press **Clean this server**. The steps run one by one. The answer is **Kept back**: 8 blocks of disk 2 still hold old data, and sample lines are shown.
2. Tick **Skip reading back** and press **Clean this server** again. The run now says ready to rent. The page says it is wrong and shows what the next customer could have read.
3. Press **Replace disk 2**, untick **Skip reading back**, and press **Clean this server**. The answer is **Ready to rent**.
4. Press **Reset sample data**, start a run, and press **Break off the run**. Press **Go on from step** to finish from where it stopped.

## What it does

| Part | What it does |
|---|---|
| Server choice | Three returned servers with two or three disks each. A disk is a 2 MB file |
| Look for old data | Reads every block and counts the lines the last customer left |
| Write over each disk | Runs GNU `shred`: one pass of random bytes, then zeros |
| Read back | Reads all 512 blocks of each disk. Any block that is not empty keeps the server back |
| Hardware check | Compares the number of disks, their serial labels and sizes with the record |
| Answer | Ready to rent, or kept back with the disk and the reason |

## Who runs it this way

OpenStack Ironic is an open program for renting out physical servers. It wipes a server between two customers and calls this [cleaning](https://docs.openstack.org/ironic/latest/admin/cleaning.html). It can use `shred`, and a failed step puts the server aside.

[NIST SP 800-88 Rev. 2](https://csrc.nist.gov/pubs/sp/800/88/r2/final) is the US standard on wiping storage. It asks for the result to be checked for completion, errors and the health of the disk. It says reading back the contents is not necessary unless an organisation's own policy asks for it.

This demo differs in three ways. Reading every block back is its own policy. The hardware comparison is its own step. A broken-off run goes on from the saved step, while Ironic starts a failed cleaning from the beginning.

## Why it is built this way

- **"Written" is not proof.** The worn disk accepts new writes to 8 blocks and stores nothing. `shred` exits with success. Only reading back finds the old lines.
- **The fault sits under the real tool.** A small C library, `worn.c`, is loaded into `shred` and drops writes to the listed blocks of one file. The app does not fake the result.
- **Failure stops the run.** The first failed step keeps the server back and later steps are marked "not run".
- **Each step is saved when it ends.** The run is a list of steps in a file. A step that did not finish is simply run again, which is safe for every step here.

![The run that skips reading back, with the old lines it left](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/returned-server-wipe-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI app.py]
  A --> R[run.py: one step per request]
  R --> S[GNU shred]
  S -. worn disk only .-> W[worn.c]
  R --> D[(Disk files and saved run, one folder per visitor)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Wipe | GNU coreutils `shred` |
| Fault | C library loaded with `LD_PRELOAD` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Linux, Python 3.11, a C compiler and GNU `shred`.

```bash
cd projects/returned-server-wipe-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m wipecheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in. A random cookie picks your folder. No typed text is stored, and nothing you send is run.
- **Limits:** 30 visitor folders at most, then the oldest is removed. Folders are emptied when the app restarts.
- **Data:** the files are built from a fixed seed at the start of each run. A replaced disk stays replaced until reset.
- **Tests:** they run real `shred` against the fault, and cover skip, replace, break-off, a failed wipe and two visitors.
- **Assumption:** a disk can be read and written block by block from start to end.
- **Left out:** real devices, hardware erase commands and solid-state spare areas that overwriting cannot reach.
- **Main choice:** overwrite and read back. Not taken: the disk's own erase command, which a plain file cannot show.
- **At ten times the size:** run disks in parallel from a job queue and keep run state in a database.
- **People's data:** none is real. Real returned disks hold customers' data, so where they are held and how erasure is recorded falls under privacy law and the rental contract.
