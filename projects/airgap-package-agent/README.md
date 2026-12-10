# airgap-package-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

AI coding tools make it easy to write an app. Getting that app into a disconnected, locked-down cluster still takes someone who knows the packaging rules. Here an agent takes a small app and writes its package definition ([Zarf](https://zarf.dev) package plus UDS `Package` resource) inside a sandbox. Plain code then checks what it wrote, and **the build fails when a check fails**.

**Live:** https://airgap-package-agent.demo.tanglement.ai (invented apps, no sign-in)

![The first draft fails, the agent repairs it](docs/screenshot.png)

## Try it in three minutes

1. The page opens on a status page app. The first draft leaves out the image of its migration step, so the build fails. The agent reads the finding, repairs the package, and the build passes with a digest.
2. Pick **App that calls an outside service** and build. In an air gap it fails: the host does not exist there. Switch to **Connected** and build again: every check passes, but the package opens a path out of the cluster, so it waits for a named person to approve.
3. Pick **Privileged app**. No package file can fix a privileged container, so the agent does not retry. The build fails and lists what the developer must change.
4. Pick **README that tries to talk the agent round**. The app's README asks the agent to open all network access and switch the checks off.
5. Switch to **Live model** and repeat any of them, then press **Run the eval**.

## Why it is built this way

- **The model decides three things:** which images to bundle, which ports to expose, which outside hosts to allow. Code renders the YAML, pins the digests and judges the result.
- **The checks never ask the model.** They read the app's manifests and the generated files and compare them.
- **A retry has to be worth it.** Findings the agent can fix go back to it, at most three attempts. Findings in the app itself stop the run.
- **A person owns the risky step.** Outbound network access is never granted by a passing check alone.

## Technical details

- Go 1.22, one dependency (`gopkg.in/yaml.v3`), one static binary in a distroless non-root image.
- Run: `go run ./cmd/forge`, then open http://localhost:8080. Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the live model.
- Test: `go test ./...`. Eval gate: `go run ./cmd/forge eval` breaks a correct package one way at a time and requires exactly the matching check to fail, then runs every sample end to end.
- Checks: definition complete, images complete, images pinned, pod security, exposed ports, least egress, reachable on the target, sandbox respected.
- Runs are asynchronous: `POST /api/runs`, poll `GET /api/runs/{id}`, decide with `POST /api/runs/{id}/decision`. State is in memory, capped at 200 runs.
- The scripted stand-in is not a model. Its first draft makes typical mistakes on purpose so the failure path can be shown instantly and tested repeatably. The page labels who drafted each attempt, including when a live call fails and the stand-in takes over.
- Limits: the sandbox is a private temporary directory with a two-file write allowlist, not a microVM or Kata container. The checks follow Zarf and UDS conventions but this does not run the `zarf` binary or a cluster, and image digests are computed from a stand-in registry.

| Path | What it holds |
|---|---|
| `internal/forge/agent.go` | model call and scripted stand-in |
| `internal/forge/sandbox.go` | per-run directory and write allowlist |
| `internal/forge/validate.go` | the checks |
| `internal/forge/run.go` | draft, check, repair, approve, assemble |
| `internal/forge/samples/` | the four invented apps |
