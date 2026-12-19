# Demo

A weld-shop data line: edge devices stream weld telemetry into PostgreSQL through a data contract with dead-letter replay, and a defect model is trained, tested and gated before promotion.

- Live demo: https://jeevy-fabrication-demo.demo.tanglement.ai
- Code: https://github.com/MarcBittner/ai-portfolio/tree/main/projects/jeevy-fabrication-demo
- Repo path: projects/jeevy-fabrication-demo

JD stack: Python backend, SQL data pipelines, edge-device data streams, monitoring, ML model training and testing workflows
Demo stack: Python 3.12, FastAPI, PostgreSQL 17, NumPy, async HTTP simulator, vanilla JS page, pytest, Docker
JD problem: setting up and monitoring data streams between fabrication-shop edge devices and backend systems, and designing model training and testing workflows that use them
Demo addresses: full fit on the stream-to-model loop with synthetic weld data: idempotent ingest with a data contract, dead-letter replay after a firmware unit change, per-device health and sensor-drift monitoring, SQL features and query plans, a hashed dataset, a job-level split, behavioural tests and a promotion gate; it does not cover real hardware protocols (MQTT, OPC UA), a message broker, or Jeevy's real data
