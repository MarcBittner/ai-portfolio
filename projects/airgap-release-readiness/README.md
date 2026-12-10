# airgap-release-readiness

Software that runs inside a customer's disconnected network has to work the first time: there is no internet, no shell access for the vendor, and no telemetry coming back. This app answers three questions about such a release: may we ship it to this site, which environments does it support, and what went wrong when the site sends a file.

**Live:** https://airgap-release-readiness.demo.tanglement.ai (synthetic sites, no sign-in)

![A release blocked for an air-gapped OpenShift site](docs/screenshot.png)

## Try it in three minutes

1. The page opens on an air-gapped **OpenShift** site and release 2.5: **do not ship**. An image is missing from the bundle, one has no SBOM, the chart reaches for the internet, there is no direct upgrade from 2.3, and OpenShift would refuse the pods.
2. Click **Same enclave, patched release**: every check passes. Click **Bundle altered in transfer**: the signature no longer verifies.
3. Open **Compatibility matrix** and switch between releases. Every cell is computed.
4. Open **Support file from the site**. Redact the sample file, read it, release it with a name, and see each cause with the line that proves it.

## Why it is built this way

- **The ship criteria are code.** A release passes or it does not, and each failure says what to change and who has to do it.
- **The compatibility matrix is a by-product of the checks**, so it cannot drift from them.
- **A disconnected site is the normal case.** Nothing is sent anywhere. Secrets are removed on site and a person decides what leaves.
- **The model only writes the note.** Its text is shown only if every number in it appears in the facts it was given; otherwise a template is shown and labelled.

## Run it

```bash
pip install -e ".[dev]"
uvicorn airgap.api:app --port 8052     # http://127.0.0.1:8052
pytest -q
python -m airgap.evaluate              # exit 1 if the gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway for model-written notes.

## Technical details

- Python 3.11, FastAPI, one static page, one container (192 MB), no database.
- `bundle.py`: release manifest (chart images and carried images by digest, SBOM list, version window, upgrade sources) signed with Ed25519 and verified offline. The demo key is derived from a public string.
- `checks.py`: nine criteria (`SIGNATURE`, `IMAGE_MISSING`, `SBOM`, `EGRESS`, `K8S_VERSION`, `UPGRADE_PATH`, `IDP`, `SCC`, `INGRESS`) across EKS, OpenShift, RKE2 and k3s and four identity providers. `matrix()` runs them over every combination.
- `diagnose.py`: redaction (tokens, passwords, IP addresses, email addresses) and six log signatures. A file with no known signature is reported as unknown, not guessed.
- `evaluate.py`: hand-labelled sites and log lines, plus a check that no sample secret survives redaction.
- Limits: images, SBOMs and sites are simulated; no registry or cluster is contacted. Redaction is pattern based, which is why a person reviews the file. A real version would build the bundle with an existing offline packaging tool and run these checks against a test fleet.
