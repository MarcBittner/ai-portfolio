# Standalone ERP cutover desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://standalone-erp-cutover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company leaving its parent has one weekend to move to NetSuite and then has to close its first
month. This desk rehearses that: what the trial load got wrong and which records did it, whether the
weekend still fits when a task runs late, whether to go, and which close steps are blocked.

- Trial load: five seeded faults (unmapped account, missing currency rate, duplicate vendor,
  reversed sign, money owed to the former parent landing in trade payables).
- Cutover weekend: task dependencies, the tasks that set the finish, delay any task.
- Go or no-go: four gates, leftover access of the former parent, a short note for the CEO.
- First close: each step waits for the data under it.

All data is made up. Nothing connects to NetSuite, and no language model is used.

Run: `./run.sh`, then open http://localhost:8080. Tests: `pytest`.
