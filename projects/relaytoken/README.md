# relaytoken

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Go 1.23+](https://img.shields.io/badge/go-1.23+-00ADD8.svg)](https://go.dev)
[![go vet + gofmt](https://img.shields.io/badge/lint-vet%20%2B%20gofmt-00ADD8.svg)](https://pkg.go.dev/cmd/vet)

![relaytoken](docs/screenshot.png)

Scoped, least-privilege access tokens for real-time WebRTC rooms, with an adversarial breaker suite that proves the token model holds, a grant-risk linter and a threat model.

**Live:** https://relaytoken-ys1f.onrender.com (free instance; the first load can take ~30–50 s to wake). Synthetic sample data; also runs on your own data.

## Try this

1. Open the live demo and mint a token from a role template.
2. Verify it against a room and capability.
3. Run the breaker suite and read the block rate.

## Architecture

- Builder mints from vetted role templates; verifier checks signature, expiry, room and capability.
- Breaker forges, downgrades, tampers, replays and expires tokens against the public verify path.
- Linter explanation is optional LLM text; it never changes a verdict.
- **Go** service built on an open-source token library.

## Run locally

```bash
cd projects/relaytoken
./run.sh demo      # offline: mint, verify, breaker, lint
./run.sh serve     # http://127.0.0.1:8080
./run.sh test      # go test ./...
```

## Tests

Go test suite (`go test ./...`); run on CI by [projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml).

## More

Full reference (architecture, design decisions, API, evals, deploy, env): [docs/DETAILS.md](docs/DETAILS.md).

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
