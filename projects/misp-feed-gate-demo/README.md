# Screening a MISP event before it becomes detection rules

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://misp-feed-gate.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A threat feed loaded as it comes alerts on public DNS, your own hosts and old addresses. This app
screens a MISP event first, then writes the rules.

**Live demo: [misp-feed-gate.demo.tanglement.ai](https://misp-feed-gate.demo.tanglement.ai)**

The event and the logs are invented.

## Try it

Press **Start guided tour**, or press **Screen the event**, overrule one decision, and read the rule files.

## What it does

- **Screening**: holds malformed values, duplicates, `to_ids` off, public resolvers, internal addresses, common services, empty-file hashes, TLP:RED, low source reliability and indicators past their age limit.
- **Rules**: Suricata, YARA (by file hash), a Splunk lookup with a sample search, and Elastic detection rules (switched off).
- **Replay**: counts alerts on one invented day of logs, with and without the screen.
- **Transfer**: one zip with a SHA-256 list, for carrying to a network with no internet.

It reads MISP event JSON that you paste; it is not connected to a MISP server or to any of the four tools,
and the rule files were not loaded into them. The lists it screens against are a few short ones written
for the demo. Nothing you paste is stored.

## Run it

```bash
pip install -e ".[dev]" && PYTHONPATH=src uvicorn feedgate.api:app --port 8080
pytest
```
