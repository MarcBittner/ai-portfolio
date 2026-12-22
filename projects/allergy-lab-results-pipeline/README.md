# allergy-lab-results-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://allergy-lab-results-pipeline-demo.tanglement.dev

![incoming lab messages, a patient chart and a cited answer](docs/screenshot.png)

An allergy clinic gets blood test results from labs in two different formats. Someone has to get each one into the right patient's chart, once, without guessing. This demo files them automatically, holds anything doubtful and says why, and answers questions about a patient by quoting the record. All patients and results are invented.

## Try it
1. Press **Receive today's lab messages**. Six new messages arrive under two older ones: three are stored, one is a resend marked *duplicate*, and two are held as *dead-letter*.
2. Read the two held rows. One uses a lab code the clinic has not confirmed. The other has a date of birth that does not match the chart.
3. Press **Confirm f256 = Walnut and replay**. That message is filed and Walnut appears in Ava Reyes's chart. The date of birth mismatch stays held.
4. Under **Ask this chart**, keep the question *Any reaction to peanut?* and press **Ask**. You see the clinic note and the lab result, each with its source.
5. Ask `penicillin history?`. Nothing in the record mentions it, so no answer is given. **Reset sample data** starts over.

## Why it is built this way
- The queue carries only a storage key, never patient data. The raw message stays in one encrypted bucket.
- A message is filed once. A conditional write on its message id turns a resend into *duplicate*.
- A wrong patient is worse than a late result, so a date of birth mismatch is never filed and has no override.
- Answers are quoted from that one patient's records. No matching text means no answer.

## Technical details
- Python 3.11. Lambda handlers for ingest and the SQS worker, using boto3 with S3, SQS (with a dead-letter queue) and DynamoDB. FastAPI REST API (`/docs`) calls the same handlers.
- `template.yaml` (AWS SAM) declares the bucket, table, queues and functions with per-function IAM policies.
- The running demo is one Docker container. AWS is emulated inside it by moto, so nothing touches a real AWS account and data resets on restart.
- Parses HL7 v2 `ORU^R01` and FHIR R4 bundles. The clinic summary is SQL (SQLite) over the latest result per patient and allergen.
- Retrieval is BM25 ranking over one patient's results and notes. No language model is called.
- Tests (pytest): parsing, class boundaries, duplicate, hold and replay, cited and refused answers, and that the template matches the code.
- Not included: sign-in on the demo, a real AWS deployment of the template, a full HL7 or FHIR validator, clinical decision support.

```sh
docker build -t allergy-lab-results-pipeline . && docker run -p 8080:8080 allergy-lab-results-pipeline
```
