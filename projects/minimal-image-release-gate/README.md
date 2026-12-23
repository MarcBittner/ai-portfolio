# minimal-image-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://minimal-image-release-gate-demo.tanglement.dev

![image portfolio with rebuild candidates](docs/screenshot.png)

A team that publishes small, hardened container images has to answer quickly when a library gets a security fix: which published images still ship the old one, and is each rebuild safe to release? This demo rebuilds them, checks the result and releases only what passes. The images, packages and advisories are invented.

## Try it

1. Press **Reset sample data**. Three images read **rebuild needed** and `fluent-bit` reads **blocked**.
2. Press **Rebuild affected images**. The three change to **ready to promote**, each with a new candidate digest.
3. Press **Open nginx**, read the stages and package changes, then press **Promote to stable**. Under **Superseded releases**, press **Retire**.
4. Press **Open fluent-bit**. Four checks fail: it has a shell, setuid files, runs as root and is over its size budget. **Promote to stable** is disabled.
5. In **Image definition**, delete `, bash, passwd`, add a line `run-user: _daemon_` above `platforms:`, and press **Build and test**. Every gate passes and you can promote it.

## Why it is built this way

- Checks read the built image, not the definition, so a file that arrives by accident with a whole package is still caught.
- Promotion moves the tested digest to stable without rebuilding, so what was tested is what ships.
- A finding blocks a release only when it is critical or high and a fix exists. The rest stay listed, because a rebuild cannot remove them.
- Builds are reproducible: the same definition and package versions give the same digest, so a new digest means something changed.

## Technical details

- Python 3.11 and FastAPI (`/docs`); compliance checks are a Bash script, `src/releasegate/rootfs-check.sh`.
- A rock-style YAML definition resolves to package slices and becomes an OCI image per platform (amd64, arm64): layer, config, manifest and index, addressed by SHA-256.
- Each passing build gets an SPDX 2.3 SBOM, a SLSA-style provenance statement and an Ed25519 signature that is verified before promotion.
- `python -m releasegate definition.yaml out/` runs the same gates from a pipeline, writes an OCI layout and exits 1 when blocked.
- Tests (pytest) cover Debian version ordering, reproducible digests, each gate, promotion, retirement, bad definitions and the command line.
- Not included: compiling upstream source (files in the layers are placeholders and sizes come from the invented package index), a registry, a real vulnerability feed, a managed signing key, sign-in. State is in memory, shared by visitors and reset on restart.

```sh
docker build -t minimal-image-release-gate . && docker run -p 8080:8080 minimal-image-release-gate
```
