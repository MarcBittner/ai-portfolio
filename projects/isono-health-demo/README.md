# isono-health-demo: scan upload and review pipeline

Independent portfolio demo built for iSono Health; not affiliated with iSono Health and not their product.

A simulation of the path a breast ultrasound scan takes from a clinic device that goes offline to a clinician's viewer: queued on the device, resumable chunked upload that is idempotent by scan id and checksum, verify, de-identify, convert, index, then a three-plane viewer, an audit log, an upload SLO and a model promotion gate. Every patient, clinic, scan and score is synthetic. The volume in the viewer is a procedurally generated phantom, not a medical image. This is not a medical product and makes no compliance claim.

## Three screens

1. **Device queue and upload.** Three invented clinics, one device each, one offline with three scans waiting. Break it buttons create a new scan and upload it in 8 chunks: offline mid-upload (resume from the last stored chunk when the device returns), a corrupt chunk (rejected, retried with 1 s, 2 s, 4 s backoff, then indexed), a corrupt chunk on every retry (dead-letter, then Requeue on screen 3) and a duplicate upload (scan count unchanged). Click any scan for its stages, events and the de-identification before and after.
2. **Viewer.** Axial, coronal, sagittal and radial planes of a synthetic volume with a slice slider, simulated load time, cache hit or miss, storage tier and an invented cost per scan per month. Cold scans restore into a 10-slot cache; opening again is a hit.
3. **Ops and compliance.** Audit log of every access decision, a role test (front desk is denied), upload SLO with burn rate and error budget, the dead-letter queue, an investigational model with three versions where promotion is refused without a passing evaluation run, and the Terraform for GCP (Cloud Run, Cloud Storage with lifecycle tiers, Pub/Sub with a dead-letter topic), shown for review and not applied.

## Why this fits iSono Health

The role is a cloud engineer for a device whose scans must arrive intact from clinics that go offline, be viewable quickly, and be handled securely. This demo builds that loop on GCP-shaped pieces: a Python FastAPI pipeline, a TypeScript viewer in a canvas, infrastructure as code, an SLO with an error budget, role-based access with an audit trail, and an MLOps gate where an investigational model cannot be promoted without a passing evaluation. It reuses patterns from the author's other portfolio projects (outbox, idempotency and dead-letter from order-erp-ledger-sync; the access and SLO checks from the data-pipeline and SLO kits; the eval gate from clinical-ai-eval-harness). It is a model built from public descriptions of the product and the job posting; nothing here is iSono's design, data or numbers, and the author has no production experience with their system.

## Where AI is used

Nowhere on the page. The model card is a registry entry with recorded scores on an invented evaluation set, and promotion is decided by a threshold check in code (Rules engine (no model)). There is no model call and no LLM gateway use. All AI features of the real product are described by the company as investigational; this demo treats the card the same way.

## Technical details

- `src/isono_health/pipeline.py`: the whole simulation on a virtual clock. Upload protocol: `begin` (idempotent by scan id and checksum, a different checksum under the same id is a 409), `put_chunk` (sha256 checked per chunk, 422 on mismatch, repeats ignored), `complete` (409 with the missing chunk list, a second complete returns the existing scan). The device simulator drives the same functions through retries with backoff and a dead-letter queue. SLO and error-budget maths, tier by age (hot to 30 days, nearline to 90, then coldline, matching the Terraform lifecycle), role policy and the model gate.
- `src/isono_health/api.py`: JSON endpoints and the page. State is per visitor session (header `X-Session`); Reset restores the seed. `GET /health` returns 200.
- `web/`: TypeScript viewer (strict, `tsc` build, Vitest). `volume.ts` generates the phantom from a seeded PRNG, `slicer.ts` returns slices for the four planes and has the slice cache, `viewer.ts` paints a canvas.
- `src/isono_health/infra/main.tf`: GCP resources, not applied.
- Constants on the page: 8 chunks per demo scan, 3 attempts, backoff 1, 2, 4 s, SLO 99% over 30 days (invented counts), tier prices invented.

## Run and test

```bash
pip install -e ".[dev]" && pytest -q          # pipeline and API
cd web && npm ci && npm test && npm run build  # viewer; build output goes to web/dist
docker build -t isono-health-demo . && docker run --rm -p 8080:8080 isono-health-demo
```

The Docker image builds the viewer in a Node stage and serves it from the same FastAPI service on `$PORT`.
