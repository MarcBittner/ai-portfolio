# Linux fault bench

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A broken deployment, one cause: find it in the command output, fix it, prove it, and get the incident note.

Live: https://linux-fault-bench.demo.tanglement.ai

## What it does
- Three incidents: a Jenkins build on a full disk (deleted log still held open), a Kubernetes release in CrashLoopBackOff (memory limit), one server that cannot reach an API (stale `/etc/hosts` line).
- Each has tempting fixes that do not help, and one that is refused.
- An incident closes only after checks pass since the last change, and only if output read before the fix showed the cause.
- The note gives cause, evidence, fix and a Bash check to keep it from returning.

It is a simulation. Hosts, addresses and command output are made up; no command is executed. The server keeps no state: the page sends its actions and they are replayed.

## Run
`./run.sh setup && ./run.sh serve` · `./run.sh test` · `./run.sh lint`
