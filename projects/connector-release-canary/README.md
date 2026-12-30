# Connector release canary

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://connector-release-canary.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Many connectors ship in one release. One total error rate hides a small connector that broke. This
gate judges every connector against the version now live and says widen, hold or stop, names what
failed, and writes the note and the per-connector version list. Connectors, traffic and failures are
made up.

- Replay four releases minute by minute, or paste your own counts.
- A connector is failing when its error rate is above the live one by more than the margin and that
  many failures would come by chance less than once in a thousand times.
- Under the needed number of calls the answer is hold, not pass.
- As a pipeline step: `python -m relcanary.gate canary-counts.csv 2 50` exits 0, 1 (stop) or 2 (hold).

```
pip install -e '.[dev]'
pytest
uvicorn relcanary.api:app --port 8080
```
