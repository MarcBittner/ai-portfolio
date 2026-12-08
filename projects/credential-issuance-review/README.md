# credential-issuance-review

A reviewer for digital credential projects. A government agency wants to hand out a digital driving licence, a professional licence or a benefits credential. This tool takes the agency's requirements, its legacy records and its integration logs, builds the issuance flow, and checks every piece of it against the standards before anything is called ready. When something fails, it says why in the agency's own terms, with the log line or record that proves it, and proposes the fix. An AI drafts the project note and explains failures; it never decides a verdict.

**Live:** https://credential-issuance-review.demo.tanglement.ai · Three fictional agencies, synthetic records.

![The broken engagement, diagnosed](docs/screenshot.png)

## Try this (about 3 minutes)

1. Press **1. Analyze the engagement**. The motor-vehicles agency's six requirements become a nine-week plan of six workstreams with owners and dates, and a risk list in which every risk quotes the line of the agency's own text that raised it. The plan note is written by a model and says which one.
2. Press **2. Generate and validate**. The licence records become an OpenID4VCI offer, issuer metadata and three ISO 18013-5 mobile licences. All 17 rules pass, so the flow is marked READY.
3. Press **3. Same on the broken customer**. A benefits agency with a mainframe export: two of four records cannot be mapped, the issuer is on plain http, the offer has no one-time code, social security numbers are copied into the credential and there is no revocation list. NOT READY, 8 findings.
4. Press **4. Diagnose it**. The root cause comes first: the mapping reads dates as day/month but the export is month/day. The evidence is the log line (`'05/14/2025' does not match format '%d/%m/%Y'`) and the records. Two more records parse without error and would have been signed with wrong dates; the tool says so.
5. Press **5. Apply the fixes**. Fixing the first causes exposes a new one: the signing certificate ends before the longest credential does. Press **Apply proposed fixes** once more and the flow passes. Nothing was marked ready before every rule passed.
6. Press **6. Eval**. Per-rule precision and recall over 150 generated engagements with injected faults and clean controls.

You can also paste any W3C credential or mdoc JSON in box 4 and get the findings.

## Why it is built this way

- **The code decides, the model explains.** Dates, certificates, algorithms and verdicts come from small tested functions. A model reply is kept only if every figure in it appears in the facts it was given; otherwise the page shows the computed text and says so.
- **Ready means every rule passed.** There is no override. Records that cannot be mapped are reported, never dropped quietly.
- **Evidence over assertion.** Each cause shows the record values and log lines it came from, so a customer's project lead can check it without trusting the tool.
- **Honest about the model.** The page labels which model answered, or "offline rules" when none did.

## Run locally

```bash
cd projects/credential-issuance-review
./run.sh setup
./run.sh demo      # the three engagements in the terminal
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database. The server is stateless: the page keeps the settings it has changed and sends them with each request.
- `standards.py`: 17 rules over three artefacts. OpenID4VCI issuer metadata (https issuer) and offer (pre-authorized grant needs `tx_code`; offered configuration ids exist in the metadata). W3C VC Data Model 2.0 (`@context` starts with the v2 context, `VerifiableCredential` in `type`, `validFrom` before `validUntil`, expiry present, no sensitive claims, Bitstring Status List entry with purpose, index and https list). ISO 18013-5 mdoc (docType, digest algorithm, all 11 mandatory mDL elements, `age_over_NN` booleans). Two agency policy rules: signature algorithm in ES256, ES384, EdDSA, and certificate validity covering credential expiry. Evaluation date is fixed (2026-12-01) so results reproduce.
- `build.py`: legacy records to credentials. Date format is configurable; `infer_date_format` returns the one format under which every date field parses, or none if several fit. A failed record becomes a `map.parse` finding. When no record builds, credential-level checks are reported as deferred rather than passed.
- `diagnose.py`: each rule maps to a configuration setting and a patch (https upgrade, `tx_code`, drop `ssn`, status list URL, inferred date format, certificate end = latest source expiry + 30 days). Evidence is the violating values plus matching non-OK log lines. Silent day/month swaps are counted by re-parsing under the inferred format. `flow.converge` applies patches until the validator passes (the broken engagement takes two rounds).
- `plan.py`: seven workstreams selected by keyword over the requirement text, ordered by dependency into dated weeks; risks matched against environment and log lines, each carrying its source line.
- `explain.py`, `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`); visitor id forwarded; a busy 429 is retried, hourly or daily limits are final. Tiers `fallback` and `offline` are labelled. Number validator: every figure of two or more digits in the reply must occur in the facts.
- `evaluate.py`: 150 trials over three base engagements, 0 to 3 faults from 10 injectors (one per rule family), near-miss negatives in the unit tests (ES384 algorithm, an extra harmless claim). Gate: precision and recall at least 0.95 per rule, fixes converge in at least 95% of faulty engagements, tagging accuracy at least 0.9 on 20 labelled sentences. The injectors were written alongside the rules, so this is a regression guard, not a benchmark.
- Limits: credentials are structured JSON, not real signatures, SD-JWT or CBOR; the status list is not fetched; the rules are a profile of the standards, not a conformance suite. A real engagement would feed the same validator from the issuer's actual output and a conformance test suite.
- Container: `Dockerfile`, serves on `$PORT`, `GET /health`, read-only friendly, 256 MB.
