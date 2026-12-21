# federal-health-ai-change-gate

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-API%20%2B%20page-009688.svg) [![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

**Live demo:** https://federal-health-ai-change-gate-demo.tanglement.ai

A coding assistant wrote a change for a federal healthcare system. This gate checks it with something other than the assistant before it ships. It reads the code the assistant added (Spring Boot and Python), reads the patient records the change produces (FHIR and HL7), compares the assistant's own description with what it found, and names the NIST 800-53 controls each problem touches. All code, patients and records are invented, and this is not a certification of anything.

## Try it (about three minutes)

1. Pick **Patient lookup endpoint (Spring Boot)** and press **Run the gate**. The verdict is BLOCK with exit code 1. The description says "No PHI is logged" and "Queries are parameterized"; the gate shows both claims contradicted, with the line that proves it.
2. Pick **EHR export worker (Python)**. Besides the hard-coded token and the switched-off certificate check, the sample FHIR Patient has a birth date written as `03/14/1980` and the HL7 message has no patient identifier. Both are reported.
3. Pick **Export refactor with role check**. It passes, and every claim it makes holds.
4. In **Ask the control library**, search "patient birth date written to a log". Retrieval returns the two audit controls, AU-9 and AU-3, with a similarity score and whether the control is in the FedRAMP Moderate baseline.
5. Press **Run the self-test**. Each check must fire on a bad fixture, stay silent on a good one, and find its expected control in the top three.
6. Paste your own change at the bottom.

## Why it is built this way

- Code reviews of generated code fail when the reviewer trusts the description. Here the description is treated as a set of claims, and each claim is checked against what the code does.
- A test that asserts `true` passes forever, so it is flagged. A generated test that cannot fail is not evidence.
- FHIR and HL7 output is checked field by field, so a malformed record is rejected before it reaches a downstream system.
- No model decides the verdict. Rules do, so the same input always gives the same result and the result can be audited.

## Technical details

- Python 3.11, FastAPI, a single-page front end. Run locally: `pip install -e ".[dev]" && uvicorn changegate.api:app` (set `PYTHONPATH=src` if not installed).
- `checks.py`: seven code rules (secret in source, SQL built from strings, PHI in a log, endpoint without authorization for Spring `@*Mapping` and FastAPI routes, MD5/SHA-1, certificate verification off, a test that cannot fail), a FHIR Patient validator, an HL7 v2 MSH/PID validator, and the claim matcher.
- `controls.py`: 16 control paraphrases and a vector index. The embeddings are hashed word and character-trigram vectors with cosine similarity, computed locally. They are not a neural model; the same interface takes one (for example Amazon Bedrock or an Anthropic embedding endpoint) behind `embed()`.
- The API: `GET /api/changes`, `POST /api/validate` (code, description, outputs), `POST /api/validate/{id}`, `GET /api/controls/search?q=`, `GET /api/selftest`, `GET /health`.
- The gate result carries an exit code (0 or 1) so the same call can sit in a pipeline step in a DevSecOps flow.
- Tests: `pytest` covers each sample, the claim verdicts, the self-test and retrieval. CI is `projects-ci`.
- Control wording is a short paraphrase made for the demo, not NIST text.
