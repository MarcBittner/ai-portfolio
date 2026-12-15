# Edge-to-cloud fleet health and staged release console

A console for the day an infrastructure team ships a release to a fleet of site edge devices plus a regional cloud: 24 invented sites in 5 regions, per-region SLO tiles, a staged rollout whose burn-rate gate halts and rolls back by itself, and an EU data-residency check. All data is synthetic.

Independent portfolio demo built for Protex AI; not affiliated with Protex AI and not their product.

**Live:** https://protex-ai-demo.demo.tanglement.ai (after deploy).

## Try this (about 3 minutes)

1. Fleet health: open a site tagged with a fault (US-E-04, AP-02) and read its 7-day charts.
2. Staged rollout: start release v2.14. Ring 1 (2 sites) passes; at ring 2 (20%) the Edge B sites regress latency, the gate halts, the sites roll back to v2.13, and the page shows burn rate, budget burned and traces. Then write the incident summary. Start v2.15 to see a clean release promote to all 24.
3. Residency and cost: the EU tile is green. Place an EU clip in a US bucket and it turns red and names the clip. The cost panel flags the one anomalous day.

## Why this fits Protex AI

The role is infrastructure management for a computer-vision safety product: cameras feed an on-site edge device, only short event clips and metadata reach a regional cloud, and the posting asks for AWS, Terraform, CI/CD for cloud and edge, SRE and observability, GDPR and cost management. A single-service SLO demo does not show that shape. This console does: release day for a fleet, where one device type regresses, the burn-rate gate stops the rollout before the whole fleet has it, EU clips provably stay in the EU, and cost has an anomaly flag. My record is cloud and platform engineering and SRE; this build is the proof for the edge-fleet and residency angles, and claims no production edge experience.

## Technical details

- Python 3.11, FastAPI, Pydantic; static single-page front end (plain JS, no package.json).
- `data.py`: seeded telemetry (7 days hourly, 24 sites, two device types) with three planned faults: RTSP stream flaps (US-E-04, day 3), edge disk fills (AP-02, day 6), a bad build (v2.14, Edge B only).
- `rollout.py`: three rings (2 sites, 5 sites, all 24). Each ring bakes 6 simulated hours; `evaluate_gate()` halts when bake burn rate (bad-event ratio over the 1% budget) is at least 2.0x. The halt and rollback are decided by that function alone.
- `summary.py`: the only AI use. Text only; it never feeds the gate. With `LLM_GATEWAY_URL` set it asks the shared gateway with a bounded timeout; otherwise, or on timeout, a template writes the text and the page labels which one answered. The guided path needs no model call.
- `residency.py`: every EU site's clips must sit in an EU-region bucket; the check names violating clips.
- Cost: invented daily figures per region; a day is anomalous above 1.5x the region's median.
- State is per visitor session (header `x-session-id`) and reset on load.
- `src/protex_fleet/files/`: the Terraform (AWS Lambda, S3, CloudWatch) and GitHub Actions release workflow shown in the page; never applied.
- Deploy contract: `Dockerfile` (non-root, `$PORT`), `GET /health`, `oracle.conf`, no writes outside memory.

## Run and test

```bash
pip install -e .[dev]
uvicorn protex_fleet.api:app --port 8080
pytest
```
