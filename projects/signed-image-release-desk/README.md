# signed-image-release-desk

You ship a product as a container to customers who run it themselves. This app answers four questions about each update: may we publish it, can the customer trust what arrived, why did the build fail, and which old images are safe to delete.

**Live:** https://signed-image-release-desk.demo.tanglement.ai (synthetic product and registry, no sign-in)

![A release blocked because two builds of the same source differ](docs/screenshot.png)

## Try this (about three minutes)

1. Open the page. A bug-fix release has already run: both CPU types built, built twice with the same result, scanned and signed.
2. Pick **2. Build that is not reproducible** and run it. It is blocked, and the app names the steps whose bytes changed.
3. Pick **3. Unsafe Dockerfile and an old library**. It is blocked on lint findings and a known vulnerability.
4. In section 2, deliver the release, then try **Swap a layer** and **Move the tag**. The customer site refuses each, and shows which check failed.
5. In section 3, press **Triage this failure**. A model reads the log, and the line under the answer says which model it was, or that its answer was thrown away.
6. In section 4, plan the cleanup. Compare it with "expire untagged images", which would break customer sites.
7. Run the evaluation.

## Why it is built this way

- **Code decides, the model reads.** Publishing, delivery and deletion follow tested rules. The model only helps a person read a failed build.
- **A model answer must point at the log.** If the line it quotes is not there, the answer is discarded.
- **Sign the digest, not the tag.** Tags move.
- **Retention starts from what customers run.** Age and tags alone do not know that.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8040
./run.sh test
./run.sh eval     # triage accuracy per class and two safety checks, with a pass/fail gate
```

Set `LLM_GATEWAY_URL` to use a model. Without it, triage uses pattern rules and says so.

## Technical details

- Python 3.11, FastAPI, one static page. One container, 256 MB, everything in memory.
- `oci.py` writes real OCI bytes: tar layers, gzip, image config, a manifest per architecture and an index, all addressed by sha256. Reproducibility comes from a fixed `SOURCE_DATE_EPOCH`, sorted entries and a fixed gzip header. There is no Docker daemon and no `RUN` step is executed; layer contents are small synthetic files.
- `sign.py`: an in-toto statement with SLSA provenance fields in a DSSE envelope, ECDSA P-256. The delivery check verifies the signature, the subject digest and the builder id, then rehashes every blob. It is the same shape as Cosign verification but is not Cosign: no transparency log, no keyless identity, and the key lives only in this process.
- `policy.py`: a short Dockerfile linter, version matching against a made-up advisory list, semver bumping, and retention. Per-architecture manifests are kept exactly as long as an index that lists them.
- `triage.py`: calls a shared OpenAI-compatible gateway, requires JSON with a known class and a verbatim log line, and falls back to pattern rules. The next action comes from a fixed list per class; the model's own suggestion is shown as unchecked, because a small model often names the right class and a wrong remedy. When model and rules disagree the page says so.
- `evaluate.py`: eleven labelled logs. The rules were written for the first eight, so their score shows only that they behave as intended. The last three are held out and the rules miss all of them; the gate does not count them. The page's evaluation runs the rules, not the model.
- In production: BuildKit for the builds, Syft and Grype or Trivy for the software list and scan, Cosign with keys in a KMS, an admission policy at the customer site, and registry lifecycle rules generated from deployment records.
- Deploy: Dockerfile, `$PORT`, `GET /health`.
