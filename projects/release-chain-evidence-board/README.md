# release-chain-evidence-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://release-chain-evidence-board-demo.tanglement.dev

![release board screen](docs/screenshot.png)

A security lead with many repositories on GitHub and GitLab needs to know which releases can prove what is inside them and where they were built. This board checks each release's parts list (SBOM), signature, build record and repository settings, then says whether it may be deployed. All services, packages and advisories are invented.

## Try it

1. Open the page. The counters read **3 ship** and **5 blocked**.
2. Click **restore-orchestrator**. Four checks read **Fail**, each with what was found.
3. Press **Apply all fixes**. The heading changes to **Ships** and its row shows SLSA build level 2.
4. In **Simulate an attack**, pick **Image replaced in the registry after signing**. The signature, SBOM and provenance checks fail and show both image digests.
5. Set **Policy mode** to **Audit**. Nothing is blocked; releases with findings read **Ships with findings**.

## Why it is built this way

- Signatures are really verified. Each statement is in-toto in a DSSE envelope signed with ECDSA P-256, so a swapped image or edited SBOM fails on the digests, not on a flag.
- Audit and Enforce run the same checks, so a team can see what would break before it blocks anything.
- A risk exception has a number of days left, and an expired one stops counting.
- Every check carries its NIST SSDF (SP 800-218) practice id, so the evidence pack can go to an auditor as it is.

## Technical details

- Python 3.11 and FastAPI (`/docs`). Signing uses the `cryptography` library. One static page, no build step.
- The server stores nothing: the page sends your changes with each request. Signing keys are made at start and lost at restart.
- It also writes a Kyverno `ClusterPolicy` and a GitHub Actions or GitLab pipeline that uses Syft and Cosign. These are starting files to read; the demo does not run them.
- Tests: pytest covers the verdicts, each attack, exception expiry and signature verification from the evidence pack.
- Not included: calls to GitHub, GitLab, a registry or a cluster; Sigstore keyless signing and the transparency log.

```sh
docker build -t release-chain-evidence-board . && docker run -p 8080:8080 release-chain-evidence-board
```
