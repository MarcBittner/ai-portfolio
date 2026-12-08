# azure-bicep-walkthrough-kit

Paste an Azure Bicep template and get what a cloud trainer or reviewer needs from it: the Azure Portal click path for every resource, a security, reliability, performance and scalability review that points at the template line, an access (IAM) review, monitoring readings, two troubleshooting walk-throughs, and graded demonstration records that can be used to train or test an AI system. An AI explains each item for a new administrator, an architect or an auditor.

**Live:** https://azure-bicep-walkthrough-kit.demo.tanglement.ai · Fictional subscription, names and ids.

![The review of the starter template](docs/screenshot.png)

## Try this (about 3 minutes)

1. Press **1. Review the starter template**. Fourteen findings appear, each with the Bicep line, the Portal path to fix it and the one-line template change: management ports open to the internet, anonymous blob access, a 3-address subnet, a user holding Contributor directly. Click one to have it explained for the audience you picked; the page says which model answered.
2. Press **2. Portal walkthrough for the VM**. Each field is listed as blade, tab, field and value, read from the template.
3. Press **3. Troubleshoot**. SSH from 203.0.113.7 times out because a deny rule at priority 200 is read before the allow rule at 300; the full rule table shows the match. Then press "App gets 403 reading a blob": the app holds Contributor, which manages the account but grants no blob data actions.
4. Press **4. Read the metrics**. A slow nightly job shows CPU at 41% but the disk at 100% of its IOPS cap, with the Portal path to each metric.
5. Press **5. Training records and grading**. A deliberately thin answer to "create the storage account" scores 0.2 and the feedback lists the values it missed. Download all records as JSONL.
6. Press **6. Eval** for per-rule precision and recall.

## Why it is built this way

- **The code decides, the model explains.** The Bicep is read by a small parser, every finding and number comes from tested rules, and a model reply is dropped if it contains a figure the code did not compute.
- **Troubleshooting is evaluated, not guessed.** Network rules are applied in Azure's order (lowest priority number first, then the default rules) and roles are checked for the data actions they grant.
- **One template feeds everything.** The walkthrough, the review, the metrics and the training records all read the same parsed resources, so they cannot disagree.
- **Works offline.** No key is needed; the model is an optional switch.

## Run locally

```bash
cd projects/azure-bicep-walkthrough-kit
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no database, no state kept on the server. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `bicep.py`: tokenizer and recursive-descent reader for resources, `param`, `var`, nested objects and arrays, with a line number per property. Unevaluated expressions stay as text; simple parameter references and `${name}` interpolation are resolved. Modules, loops and conditions are skipped.
- `review.py`: sixteen rules (four pillars) with severity, line, Portal path and fix. Roles are matched by name or built-in role GUID; the role table holds a summary and whether the role grants data actions. Subnet capacity subtracts the 5 addresses Azure reserves.
- `walkthrough.py`: one builder per resource type (virtual network, NSG, public IP, NIC, storage account, VM, Log Analytics workspace, diagnostic setting, metric alert, role assignment).
- `ops.py`: `effective_inbound` evaluates NSG rules plus the three default rules for a source address and port; `diagnose_blob_403` compares assignments with data actions; metric sets are fixed samples interpreted against the template (disk type, VM size).
- `training.py`: records have a task, reference steps, expected state and required values; `grade` reports found and missing values. It checks presence of values, not reasoning.
- `explain.py`, `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`); tiers `fallback` and `offline` are labelled; every figure of two or more digits in a reply must occur in the facts.
- `evaluate.py`: 80 generated templates (35% fault injection per rule, six near-miss negatives such as an open web port, a shadowed deny rule, a dev account on LRS) scored per rule, gate 0.95 precision and recall. The generator was written alongside the rules, so this is a regression guard, not a benchmark.
- Limits: a template is read statically, not deployed; the metric sets are samples, not Azure Monitor queries; Portal labels follow the current Portal wording and can drift.
