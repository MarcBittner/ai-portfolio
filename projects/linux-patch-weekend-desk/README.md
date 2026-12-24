# Linux patch weekend desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://linux-patch-weekend-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![JavaScript](https://img.shields.io/badge/JavaScript-222?logo=javascript)](https://developer.mozilla.org/docs/Web/JavaScript)

A security patch has a deadline. On servers with graphics cards, the wrong kernel means the cards are gone after the
reboot. This desk reads what each Linux host really has and really runs, says who can be patched this weekend, stops
the rollout when the first host fails, and lists what must be signed.

**Live demo: [linux-patch-weekend-desk-demo.tanglement.dev](https://linux-patch-weekend-desk-demo.tanglement.dev)**

The hosts, jobs and CVE numbers are invented.

![The weekend at a glance: hosts that can go, wait or need a decision, and the waves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/linux-patch-weekend-desk/docs/screenshot.png)

## Try it

1. Read the first line: 9 of 12 hosts can be patched. Press **Decide on** gpu-train-02. A training job runs past the window. Three choices show what each one costs. Press **Choose this** on the advised one, then **Back to the plan**.
2. Press **Read the canary results**. `gpu-train-01` went first and lost its cards: Secure Boot refused the new driver module. `gpu-train-03` has the same setting and is stopped. `gpu-train-04` does not, and may go. Open **Ansible playbook**: the stopped host is no longer in it.
3. Press **Read the rollback of gpu-train-01**. It is back in service, its finding is open again, and **Exceptions to sign** now has three rows.
4. Press **Read the results of the other waves**. 7 hosts are proved patched. Open **Change record** for what was done and held.
5. Press **Reset sample data** and set **Next window** to 18 November. The advice for `gpu-train-02` changes, because waiting now meets the deadline.

## What it does

| Part | What it does |
|---|---|
| The window | Dates you can change, and the waves that fit between them |
| Hosts | One answer per host, with the findings and evidence behind it |
| Exceptions to sign | Findings that would pass their deadline before the next window |
| Change record | Scope, order, test and back-out as text for the change ticket |
| Ansible playbook | One play per wave, with exact package builds and a way back |
| Use my own hosts | Boxes for your own command output, and the script that collects it |
| After a wave | Reads the output of changed hosts and opens or stops the next wave |

## Why it is built this way

- **Running counts, not installed.** A fixed kernel on disk is still open until `uname -r` shows it. A fixed library is open until no service maps the deleted copy. Limit: it sees only what `collect.sh` prints.
- **Vendor builds are compared the way rpm compares them.** So a fix put into an older version is recognised, and the scanner row is called a false alarm. Limit: the advisory list must be the right one for your release.
- **The driver picks the kernel.** A GPU host gets the newest kernel that clears a CVE and has a module package for its driver, or the headers DKMS needs. Limit: a package that exists can still be refused at boot, which is why one host goes first.
- **A failure stops the hosts that share its cause.** A refused signing key holds hosts with Secure Boot on. If the cause is not known, the whole group waits, also a host planned for after the window. Limit: the key is the one cause it can tell apart.
- **Evidence opens the next wave, not a tick box.** Output collected before the window is ignored. Limit: the desk trusts the text you paste.

![A failed first host, the host that was stopped, and the way back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/linux-patch-weekend-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[collect.sh on each host] --> B[Browser, keeps the text]
  D[dnf, squeue, scan export, inventory] --> B
  B -->|POST /api/plan| P[parse.py]
  P --> R[rules.py: findings, kernel, waves, gate]
  R --> O[papers.py: change record, playbook]
  O --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules | Python 3.11, no database |
| API | FastAPI, Uvicorn, Pydantic |
| Papers | PyYAML for the playbook |
| Page | JavaScript, HTML and CSS without a build step |
| Tests | pytest, with ansible-core for the syntax check |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
pytest -q
python -m uvicorn weekend.main:app --port 8080
```

## Technical details

- **Privacy:** the server works on the text of one request and does not store it. The text stays in the browser's local storage until **Reset sample data**.
- **State:** two visitors cannot disturb each other, and a restart loses nothing, because each request carries the whole question.
- **Waves:** the first wave has 90 minutes, later ones 45, with up to four hosts. Two hosts with the same `ha_pair` go in different waves.
- **Tests:** version ordering is checked against the output of rpm itself in `tests/rpm_vercmp.txt`. The plan for the sample fleet was worked out by hand. The playbook passes the syntax check of `ansible-playbook`, but it has not been run on real hosts.
- **Limits:** 400 hosts, 6 MB of text and 30,000 findings per request. At 1,500 packages a host, 6 MB is about 90 hosts. Evidence older than 72 hours is refused.
- **Not included:** Windows hosts, the real-time kernel, AMD cards, a play for a host patched outside the window, live connections, sign-in, and a signature workflow.
