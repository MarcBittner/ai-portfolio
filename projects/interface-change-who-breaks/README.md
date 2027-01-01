# Which teams break when a shared interface changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://interface-change-who-breaks.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![gRPC](https://img.shields.io/badge/gRPC-244c5a)](https://grpc.io/)
[![Protocol Buffers](https://img.shields.io/badge/Protocol_Buffers-4285F4)](https://protobuf.dev/)
[![buf](https://img.shields.io/badge/buf-151fd5)](https://buf.build/docs/breaking/)

If you look after a service that other teams' programs call, a small edit to its interface can break them. This demo makes the edit, lets the old programs really call the changed service, and shows who stops and who reads a wrong value without noticing.

**Live demo: [interface-change-who-breaks.demo.tanglement.ai](https://interface-change-who-breaks.demo.tanglement.ai)**

The service, the teams and every value are made up.

![The five changes beside the four teams and their results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interface-change-who-breaks/docs/screenshot.png)

## Try it

1. Leave **Rename a field** picked and press **Try the change on the old programs**. Billing, Support and Orders stay safe. Reports reads "speed 0 Mbps" with no error.
2. Read **Rule check: buf breaking**. The default rules and the JSON rules flag the change. The wire-only rules pass. The page says why the calls and the rules differ.
3. Press **Take the safe way**. Three steps run: add the new name, move the teams, remove the old field. All four teams stay safe at each step.
4. Press **Send it twice at once**. Two copies of one create request make one connection. The same key with another speed is refused.

**Show me in 4 steps** walks through the same path. **Reset sample data** brings back the first view.

## What it does

| Part | What it does |
|---|---|
| The change | Five edits: add a field, rename it, use its number again, change its type, remove a method |
| Four teams | Each runs its own program: three built from different versions of the file, one reading JSON by key name |
| Verdict | Safe, stops, or reads wrong, decided only from what the program read now and after |
| Rule check | `buf breaking` with three rule sets: the default, the one for JSON readers, and the wire-only one |
| Safe way | Each step is tried with calls and rules, like any other change |
| Same request twice | Two concurrent calls with one request key, then the key with other content |

## Why it is built this way

- **The answer comes from calls.** The four teams are separate programs, built before the app runs. They call the old and the changed service over gRPC on the container's own network, and the results are compared.
- **A silent wrong value is its own verdict.** With a reused field number, Billing reads the price, 24900, as the speed. Nothing raises an error.
- **Rules and calls are shown together, because they can differ.** A rename keeps the field number, so gRPC programs read it. JSON sends names, so the JSON reader finds nothing. For a rename and a reused number the wire-only rules pass although a team breaks, and the rules for JSON readers catch it. For a removed method both pass; the default rules catch it.
- **Removal comes last.** A test shows that removing the old field before the teams move breaks them again.
- **A repeated request does its work once.** The key is recorded before the work starts. A second copy waits for the first and gets its answer.

![A field number used again: three teams read wrong](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interface-change-who-breaks/docs/detail.png)

## Who runs it this way

Both pages were opened on December 31, 2026.

- [Buf: detecting breaking changes](https://buf.build/docs/breaking/) describes `buf breaking`, run locally, in CI and on its registry, with FILE as the default rule set. It states that a rename breaks generated code but leaves the wire format intact.
- [Protocol Buffers: updating a message type](https://protobuf.dev/programming-guides/proto3/#updating) lists which changes are safe on the wire.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[Go web server]
  W --> S[gRPC service from the chosen .proto]
  W --> C[Four team programs]
  C -->|gRPC| S
  C -->|JSON| H[HTTP front]
  H -->|gRPC| S
  W --> R[buf breaking]
```

## Stack

| Layer | Choice |
|---|---|
| Server and team programs | Go, gRPC, Protocol Buffers |
| Client code | `protoc-gen-go` and `protoc-gen-go-grpc`, committed under `gen/` |
| Rule check | buf 1.76.0 |
| Page | Plain HTML, CSS and JavaScript, built into the binary |
| Tests | `go test` |
| Container | Docker, distroless static |

## Run it

Needs Go 1.26 or newer.

```bash
cd projects/interface-change-who-breaks
go install github.com/bufbuild/buf/cmd/buf@v1.76.0
export PATH="$(go env GOPATH)/bin:$PATH"
go test ./...
go build -o bin/ ./cmd/...
go run .
```

Then open http://localhost:8080. `docker build .` makes the container.

## Technical details

- **Privacy:** visitors type nothing. The app stores nothing about them and logs only its own errors.
- **Limits:** two runs at a time. Another waits up to 30 seconds, then is asked to press again.
- **Data:** each run starts its own service in memory, so visitors do not affect each other.
- **Tests:** every verdict for all five changes and every safe step, early removal, the repeated request, and refused input.
- **Assumption:** some team reads the service as JSON. Here a small handler calls gRPC and writes protobuf JSON.
- **Left out:** typing your own .proto, because the team programs would not know its fields.
- **Main choice:** the service builds its messages at run time from `buf build` output. The option not taken was generated server code for every version, one more program each. `generate.sh` rebuilds the client code.
- **At ten times the size:** run the trial in CI on each change, and start the team programs in parallel.
- **People's data and legal duties:** the app holds no personal data, so it adds no duty for it.
