# self-hosted-ci-upgrade-preflight

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![upgrade screen](docs/screenshot.png)

When you ship a CI server that customers install in their own Kubernetes, you cannot log in and look. This tool checks an upgrade before it starts, and when a rollout has already failed it separates the root causes from the pods that are only red because something upstream is. It proposes a Helm values fix where one exists, says what needs a person where it does not, and builds a support bundle with credentials masked. Written in Go.

**Live:** https://self-hosted-ci-upgrade-preflight.demo.tanglement.ai. All clusters are invented.

## Try it in three minutes

1. The page opens on a **regulated bank, failed upgrade**: air-gapped, seven workloads in trouble. The tool names three root causes. The upgrade skipped a required release, which explains the migration, the API, the web app, the scheduler and the dispatcher. The artifact service does not trust the bank's own certificate authority. Telemetry is pointed outside the air gap.
2. Press **Load the fixed values**, then **Check these values**. The two configuration problems clear. The upgrade path and a stale database backup remain: no values change can fix those.
3. Choose **Unfamiliar cluster shape**: a storage class that does not exist and one image that never reached the internal mirror.
4. Choose **Every check passes, still failing**. A pod is out of memory and nothing recorded about the cluster explains it. The tool says so and asks for the support bundle instead of guessing.
5. Open **Ship a service into the bundle**: a product team's new service is blocked for four reasons that would only have shown up at a customer. **Load the fixed manifest** to see it pass.

## Why it is built this way

- Operators need the first thing to fix, not a list of everything that is red. Workloads form a dependency graph: a failure explained only by something upstream is listed as a symptom of it.
- A log line is not enough. A cause is named only when the log and a failed check on the cluster agree.
- The release gate moves customer failures to the vendor's pull request: images missing from the offline bundle, calls out to the internet, migrations that break a rollback.
- Code decides, the model narrates. The model writes the operator note from computed facts, and its reply is dropped if it states a number that is not in them. The demo works with no model at all.

## Run it

```bash
cd projects/self-hosted-ci-upgrade-preflight
go run ./cmd/preflight          # open http://127.0.0.1:8080
go test -race ./...
go run ./cmd/preflight eval     # exit 1 if any case is wrong
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes.

## Technical details

- **Checks** (`internal/preflight/checks.go`): upgrade path (a required stop release), Kubernetes version window, images present in the private mirror, private certificate authority trusted, storage class exists, restricted pod security, memory headroom for a rolling upgrade, database backup age, OTLP endpoint reachable inside an air gap. A check with a configuration answer carries the Helm values that clear it; the fixed file is parsed and checked again.
- **Root cause** (`rootcause.go`): a static dependency graph of eight workloads. A failed workload is a root when it has no failed ancestor or its own log matches a failed check; other failed descendants are listed under the root. A root gets a cause only when its log matches the signature of a failed check on that component, or of a cluster-wide fault.
- **Release gate** (`gate.go`): a YAML service manifest checked for offline bundle completeness, outbound calls, a memory request, non-root, OpenTelemetry and backward-compatible migrations.
- **Eval** (`eval.go`): thirteen cases, each a fault injected by hand into a healthy install with the expected root cause and status written first, including a healthy control, two faults at once and two failures the tool must leave unexplained. A test confirms a wrong answer key fails. The faults are the author's, so this checks the logic, not coverage of real clusters.
- **Model** (`internal/llm`, `internal/server`): one 90-token call to `{LLM_GATEWAY_URL}/v1/chat/completions`; error, offline tier or an ungrounded reply shows the built-in note, labelled.
- **Limits.** There is no live cluster and no real `helm`: cluster facts and pod states are synthetic input. A real version would collect them with a read-only in-cluster job.
- **Hosting.** One static Go binary in a distroless image, 96 MB limit, no database.
