# object-storage-workload-validator

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![a backup workload validated against an S3-compatible endpoint](docs/screenshot.png)

The first thing to build when a customer says "we want to put this workload on your object store". Paste the customer's brief. The tool reads out the workload (capacity, object size, throughput, migration, the S3 features it depends on), sizes it, and writes pass/fail criteria before anything runs. It then runs those criteria with boto3 against a live S3-compatible endpoint and reports what the endpoint actually answered. A failure is classified: a `501 NotImplemented` is a product gap, anything else is a configuration or workload problem. Product gaps come out as an evidence record (the customer's need, the exact answer observed, an interim workaround) ready to hand to Product. A language model proposes extra S3 features from the brief and writes the handover summary; it never decides a number or a verdict.

**Live:** https://object-storage-workload-validator.demo.tanglement.ai. All workloads are invented. The endpoint under test is a small built-in S3 subset, so the results describe that endpoint, not any vendor's product.

## Try it in three minutes

1. Press **2. Backup vendor with immutability**. The page reads the brief (3 PB, 16 MB objects, 90-day retention, restore of 200 TB in 48 hours needs about 9 Gbps sustained), lists the criteria it will test, runs them and shows the answers. Object lock, lifecycle rules and KMS encryption fail with `501 NotImplemented`: **blocked on product gaps**. Below, each gap is an evidence record with an interim workaround.
2. Press **3. Media archive migration**. 800 TB, 60 million objects, presigned URLs and range reads. Every criterion passes: **ready for a production review**. The page also gives the migration window (about 11 days on a 10 Gbps link), the copy count and the cutover and rollback steps.
3. Press **1. Training checkpoints and datasets**. Multipart upload and range reads pass; versioning does not. Then press **Handover summary**: the text is labelled with the tier that wrote it, and it is replaced by a template if it states a number that is not in the computed facts.
4. Open **Eval** for the eight labelled briefs and the harness table. Or type your own brief in the box.

## Why it is built this way

- Code decides, the model proposes. Numbers come from rules; a feature the model finds is kept only if the words it quotes are really in the brief and are about that feature. Its pattern guess is shown but never applied.
- Criteria are written down before anything runs, each with the sentence in the brief that made it necessary.
- The results come from real S3 traffic (boto3, path-style, multipart, ranged reads, listing pagination, presigned URLs), so the harness can be pointed at another endpoint with `S3_VALIDATE_ENDPOINT` and used as it is.
- Gaps are separated from configuration problems because the follow-up differs: one goes to Product, the other goes back to the customer.
- The demo runs with no model at all. The tests and the eval never call one.

## Run it

```bash
cd projects/object-storage-workload-validator
pip install -e ".[dev]"
uvicorn osv.api:app --port 8060      # open http://127.0.0.1:8060
pytest -q
python -m osv.evaluate               # rewrites eval-report.md, exit 1 if the gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model proposals and model-written summaries. Set `S3_VALIDATE_ENDPOINT=https://host/prefix` to validate another S3-compatible endpoint (it must accept the harness's bucket and keys; the harness creates a bucket of its own and deletes what it wrote).

## Technical details

- **Profile** (`profile.py`). Regex rules read capacity (TB/PB), average object size, peak throughput (GB/s to Gbps), retention, restore size and window, yearly growth, migration, source, tools and ten S3 features, each with the quoted evidence. `merge_model` accepts a model feature only when its quote is in the brief and contains a word that speaks to that feature, rejects unknown names, and never overrides the pattern. Known limit: negation is not understood ("7-day retention is not needed" still reads as 7 days; the eval lists it as a miss).
- **Sizing** (`sizing.py`). Object count, 12-month capacity, multipart layout (8 MB minimum part, 10,000-part ceiling), GETs per second from the throughput, listing pages of 1,000 keys, migration time at 70% of the link, restore throughput. The constants are stated assumptions in the output, not measurements.
- **Endpoint** (`s3store.py`). In-memory, 96 MB total and 40 MB per object. PutObject, GetObject with ranges, HeadObject, DeleteObject, ListObjectsV2 with continuation tokens, CopyObject, multipart (5 MiB minimum part, S3-style multipart ETag), CreateBucket. Versioning, object lock and retention, lifecycle, replication, notifications and KMS answer 501. Signatures are not verified, so the presigned check proves URL shape only (the result says so).
- **Harness** (`harness.py`). Thirteen criteria; the baseline three (integrity with MD5/ETag, listing completeness over three pages, delete) run for every workload and the rest only when the brief needs them. Outcomes: pass, or fail classified as `product_gap` (501), `configuration_or_workload` (any other protocol error), `wrong_result` (the call succeeded with wrong data) or `harness_error`.
- **Verdict** (`plan.verdict`). All pass: ready. Only product gaps: blocked on product. Any other failure: fix and re-run.
- **Model path** (`llm.py`). Two calls through `{LLM_GATEWAY_URL}/v1/chat/completions`: extraction (`max_tokens` 140, JSON only) and handover (90, three sentences, numbers checked against the facts). Tier and label are shown; busy, offline, unreachable, invalid-JSON and ungrounded replies fall back to the rule result or the template and say so. Guided inputs are fixed, so they are served from the gateway cache.
- **Eval** (`evaluate.py`, `eval-report.md`). Eight hand-labelled briefs for field accuracy and feature precision/recall, plus the harness on the three samples against the live endpoint with the expected pass/fail per criterion. Gate: fields at least 95%, features at least 90%, harness matches exactly. Briefs and labels are the author's; this checks known phrasings, not real customers.
- **Limits.** One endpoint, no authentication, no performance numbers (a loopback run says nothing about a real network), no real object counts or concurrency.
- **Hosting.** One container, 384 MB, no database, state in memory and cleaned after each run. Python 3.11, FastAPI, boto3, a single static page.
