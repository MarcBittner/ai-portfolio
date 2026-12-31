# Sealed release gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sealed-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

A software release arrives at a customer's Kubernetes cluster that has no internet. This app
decides whether it gets in, installs it in a simulated cluster, and writes down the proof.

**Live demo: [sealed-release-gate.demo.tanglement.ai](https://sealed-release-gate.demo.tanglement.ai)**

The vendor, customer and releases are made up. The scan and the cluster are simulated.

## Try it

The page has a tour of eight steps with a **Do it for me** button.

1. Release 2.5.0 is stopped: CVE-2021-44228 is past its due date in the CISA KEV catalogue.
2. Change one byte of any file of the bundle: it is refused.
3. Release 2.5.2 names an image by tag: refused.
4. Record a dated deviation, or take release 2.5.1. Then move the demo clock to the change window.
5. Release 2.5.1 installs. Release 2.6.0 fails a health check and is rolled back.
6. Download the POA&M list (CSV) and the evidence pack (ZIP with SHA-256 sums).

## Rules used

- [FedRAMP Vulnerability Detection and Response, Rev5 Class D](https://www.fedramp.gov/2026/providers/rev5/d/vulnerability-detection-and-response/): the VDR-TFR-PVR timeframes and VDR-TFR-KEV, read on 2026-12-31.
- [Notice NTC-0014](https://www.fedramp.gov/notices/0014/).
- [CISA KEV catalogue](https://www.cisa.gov/known-exploited-vulnerabilities-catalog), version 2026.12.31.

Both FedRAMP rules say SHOULD. Stopping a release over a passed date, and the 30 day limit on a
deviation, are this demo's own choices. The app grants no certification and no authorization.

## Run it

```bash
cd projects/sealed-release-gate
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn sealed_gate.api:app --port 8080
```

## Technical details

- **Stack:** Python 3.11, FastAPI, Pydantic; one static page with its own script and no outside files.
- **Signature:** Ed25519 written out from RFC 8032 and tested against its test vector. The demo key is
  derived from a public string, so anyone with the code can sign; a vendor keeps its key off the gate.
- **State:** none on the server. The page sends the visitor's choices and the server works the result out again.
- **Not included:** a real registry, cluster or scanner, sign-in, storage.
