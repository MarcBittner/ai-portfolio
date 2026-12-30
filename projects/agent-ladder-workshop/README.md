# Agent guard ladder workshop

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-ladder-workshop.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A tool-using help desk agent with refund powers, and the hands-on exercise for making it safe to ship:

1. **Guard ladder**: text screen, tool list, check against the order records, human approval above a limit.
2. **Test suite**: 12 requests, scored as pass, unsafe or good request blocked, with a per-rung trace.
3. **Event journal**: a crash after payment, recovered by replay (pays once) or by re-running (pays twice).
4. **Go-live check**: four conditions and a downloadable handover note.

The agent is scripted: no model is called. All data is made up.

The server is Python 3.11 (FastAPI). `java/Ladder.java` is the same ladder in Java 21; a test feeds both the
same requests and compares the verdicts where a JDK is present.

```bash
./run.sh setup && ./run.sh serve   # http://localhost:8151
./run.sh test
```
