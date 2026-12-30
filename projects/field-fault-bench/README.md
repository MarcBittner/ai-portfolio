# Field fault bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://field-fault-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A grounded unmanned vehicle, one hidden fault: trace it with meter readings and Linux commands, repair it safely, prove it, and hand it back.

**Live demo: [field-fault-bench.demo.tanglement.ai](https://field-fault-bench.demo.tanglement.ai)** (press *Start the tour*)

## What it does
- Three jobs: a computer that restarts under load (corroded power lead), no video after a field-made cable (swapped pins), no telemetry after an update (wrong baud).
- Volts need the battery connected; continuity and hands on wiring need it disconnected, and are refused otherwise.
- A job is handed back only after a passing preflight since the last repair, and only if a reading taken before the repair showed the cause.
- The hand-back gives the operator plain instructions and engineering a proposed product change with the readings.

It is a simulation. The vehicle, readings and command output are made up; no command is executed. The server keeps no state: the page sends its actions and they are replayed.

## Run
`./run.sh setup && ./run.sh serve` · `./run.sh test` · `./run.sh lint`
