# Default-deny cutover rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://default-deny-cutover-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A company wants to stop trusting everything that is inside its network. The risky moment is the night an old
broad permit is taken out: a forgotten service stops, and people call the support desk. This app plays that night
first, on the rule files, and says what would stop, where and why.

**Live demo: [default-deny-cutover-rehearsal-demo.tanglement.dev](https://default-deny-cutover-rehearsal-demo.tanglement.dev)**

The company, its network and its traffic are invented.

![Wave 2 is on hold: four services would stop](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/default-deny-cutover-rehearsal/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Wave 2 opens on **Hold**: it would stop 4 services. The month-end billing file is one of them, although the 21-day log has never seen it.
2. Press the row **Call recordings**. The path shows the drop: the right permit exists on line 42, but the deny on line 40 comes first.
3. Under **In use, but on no list**, a desktop reads the member database. Press **Keep 30 days**.
4. Press **Write the missing rules**. Eight narrow rules go into the draft, and the headline turns to **Wave 2 can go**.
5. Press **Show the change script** for the commands of each device, and the commands back. Then press **Wave 3**: its rules name addresses before translation.

## What it does

| Part | What it does |
|---|---|
| Waves | A verdict for each cutover night: Go, Hold, Your decision, or Waits for an earlier wave |
| What would stop | Each service, who feels it, the days it was seen, and the device and line that drop it |
| In use, but on no list | Traffic in the log that no service explains. Let it stop, or keep it for 30 days |
| Rules that stay | Are they tied to a login, narrow and logged, and what can a device without a login still open |
| Change script | Commands for Cisco ASA, AWS and Azure, forward and back |
| The files behind it, or your own | Edit the sample files or open your own |

## Why it is built this way

- **A quiet log is not proof.** Services come from a plan with their rhythm, and each one is played through the rules, seen or not. Limit: a rare job that is in neither the plan nor the log stays unknown.
- **Being seen is not a reason to allow.** Traffic without an owner gets no rule until a person decides. A kept connection gets one host-to-host rule. On the ASA it has an end date. AWS and Azure have none, so it is only in the description.
- **The whole path is played.** Each packet meets the devices in turn, with routes, static NAT, rule order and Azure's default rules. Limit: only the way there is followed. A wave changes rules and not routes, so replies are taken to pass.
- **Nothing broken is not enough.** A wave is on hold while a staff rule trusts an address alone, a rule names no ports, or a firewall rule is not logged. A `permit ip any any` keeps services alive and still fails here. Limit: only the lists the wave touches are checked.
- **New rules go in before old ones come out.** The app plays each firewall script on the old list and compares the result before it shows it. A test checks each service after each firewall command of wave 2. The AWS and Azure commands are not run anywhere.

![The draft after the missing rules were written, with the change script](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/default-deny-cutover-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: files and decisions] --> A[FastAPI]
  A --> P[asa.py and cloud.py: read the rules]
  P --> E[estate.py: follow a packet]
  E --> R[rehearse.py: play each wave]
  E --> F[fix.py: write rules]
  P --> C[change.py: script and way back]
  R --> B
  F --> B
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic, PyYAML |
| Screen | TypeScript, React 18, Vite |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/default-deny-cutover-rehearsal
cd web && npm ci && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn cutover.main:app --port 8080
```

## Technical details

- **Privacy:** the server keeps no file. The browser stores the files and sends them with each request, so visitors share nothing.
- **What is read:** ASA interfaces, routes, static NAT, objects, time ranges, extended access lists with user groups; AWS security groups; Azure inbound rules. A line in an access list that the reader does not know stops the run with its line number.
- **Not read:** source ports, port address translation, AWS network ACLs, outbound cloud rules, zone-based or next-generation policies.
- **Marking a wave:** the remark `cutover wave 2` marks the permit under it. In AWS and Azure the mark is in the description.
- **Exactness:** each service is tried on both sides of each address and port where a rule starts or ends.
- **Open ports:** the count comes from one address per staff and device segment, without a login, on five ports.
- **Limits:** 12 files, 60 services, 5000 log lines, 10 waves, 2.5 MB together.
- **Not included:** a connection to a device, sign-in.
