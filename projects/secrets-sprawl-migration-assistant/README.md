# secrets-sprawl-migration-assistant

A workbench for the engineer who moves a customer's credentials into a secrets manager. It scans a customer's repository and running environment, ranks every secret by risk with the line that proves it, writes the import plan and the order to rotate in, checks the plan before calling it ready, tracks the rollout team by team, and turns what customers say on calls into product and documentation feedback.

**Live:** https://secrets-sprawl-migration-assistant.demo.tanglement.ai. Three fictional customers; every file, value and call note is invented. Nothing you paste is stored.

![The sprawling customer: ranked secrets, rotation order, checks, rollout](docs/screenshot.png)

## Try this (about 3 minutes)

1. Press **1. Alder: a clean migration**. Seven secrets are found, each with its risk and the file and line behind every point of the score. The plan is marked READY only after seven checks pass, including a rescan of the tree after the patches are applied.
2. Press **2. Cinder: the pipeline is failing**. The plan is BLOCKED, never offered as ready. The diagnosis names the cause (the pipeline's identity can read the platform folder only, and the ledger secrets live in another), quotes the log lines, and points at the call note where the access was scoped.
3. Press **3. Brightwave: sprawl, order and rollout**. A private key removed years ago is still in history, one password sits inside a connection string and a batch job, one token was committed again after it had been imported. The rotation order puts the password before the connection string that embeds it and the deploy credential last. The rollout table shows one team not started and one stalled.
4. Press **4. What customers keep asking for**. Topics raised by two or more customers, each with the words they used.
5. Press **5. Show the eval**: per-class numbers, the cases it gets wrong, and mutated plans that must stay blocked.
6. Open "Paste your own file" in step 1 and scan your own text. Placeholders and references are ignored; values come back masked.

Tick the optional box to let a free hosted model read the notes and word the diagnosis. The page says which model answered, and says so when its answer was rejected or none was available.

## Why it is built this way

- **The code decides; the model proposes.** Risk, rotation need, order and readiness come from tested rules. A model-proposed friction item is kept only if its quote appears word for word in the customer's note; model wording of a diagnosis is kept only if it names the cause the rules found.
- **Everything shown has a source:** file and line, commit, log line number or call note.
- **No value leaves the scanner.** The plan holds paths and short fingerprints. A check fails the plan if any raw value appears in it.
- **Nothing is ready without a pass.** A blocked plan is not offered as an artefact.
- **The order is part of the product.** Rotating the deploy credential first breaks the rollout of everything else; rotating a connection string before the password it embeds breaks the service.
- **Works offline.** No key is needed.

## Run locally

```bash
cd projects/secrets-sprawl-migration-assistant
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; static page, no build step; in-memory data, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB.
- `scan.py`: value patterns (cloud keys, source-control and payment tokens, chat and mail keys, webhook secrets, private key blocks), connection strings with a password, key-name assignments filtered by placeholder rules and entropy, base64 values in Kubernetes Secret manifests, and a CLI password flag. Scans tracked files, git history blobs and the runtime environment dump. Environments come from file names; an unknown name is assumed to be production and labelled so.
- `classify.py`: groups findings into secrets by owner and key (infrastructure files take the owner of the same value found in application code), then scores: kind (1 to 4), production, committed or readable in history, same value in another place or environment, age over a year. Rotation is required when exposed and scored 7 or more, or reused; recommended when exposed and 4 or more.
- `plan.py`: import manifest (fingerprints, never values), file patches that replace a value with a reference, rotation order by a topological sort with risk as tie-break: a connection string embedding a standalone password comes after it; deploy credentials come last.
- `validate.py`: coverage, no plaintext in the artefact, ownership and unique paths, rotation order constraints, post-patch rescan, the pipeline identity's folder scope against the imported paths, and the recorded fetch success rate (95% needed).
- `diagnose.py`: signatures over secret-fetch logs in a fixed priority (blocked IP, expired identity, TLS trust, wrong environment slug, missing folder permission, missing path, rate limit, upstream); correlates the first failure with the most specific earlier call note.
- `rollout.py`: per team imported, rotated and verified counts from a ledger; stalled after 7 idle days; flags a value committed again after it was imported. `feedback.py`: friction categories (docs gap, feature request, onboarding friction, security requirement, rollout risk) with topic and owner, aggregated across customers.
- `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`); busy responses are retried twice, fallback or offline tiers are labelled.
- `evaluate.py`: 23 labelled lines for the scanner (negatives include placeholders, references, hashes and UUIDs), 5 risk cases, 14 labelled logs, 14 labelled sentences, 11 validator cases including mutated plans. Gate: scanner F1 at least 0.9, diagnosis at least 0.85, friction F1 at least 0.85, no plan wrongly marked ready. Cases were written beside the rules, so this is a regression guard, not a benchmark. Two known limits stay in the corpus: a secret under an innocuous variable name is missed, and a password policy string is flagged.
- Limits: detectors are patterns and entropy, not a verified-credential check; the rotation order models two dependency kinds only.
