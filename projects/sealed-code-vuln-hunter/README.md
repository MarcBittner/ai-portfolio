# Sealed code vulnerability hunter

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sealed-code-vuln-hunter.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Security scanners raise many warnings, and people spend time on ones that are not real. This
app looks for weak spots in a sample service, runs an attack against each one, and confirms a
warning when the attack trips a check. It comes with a fix, a signed report and an activity
log.

**Live demo: [sealed-code-vuln-hunter.demo.tanglement.ai](https://sealed-code-vuln-hunter.demo.tanglement.ai)**

The sample service and its data are invented. Its files, database, shell and network are
stand-ins in memory.

![Confirmed and dismissed findings after a hunt](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sealed-code-vuln-hunter/docs/main.webp)

## Try it

1. Press **Run hunt** and wait. Eight sample functions are examined. Open a confirmed one to see the input, what it touched and the fix.
2. Press **Build report**, then **Verify signature**, then **Alter one byte and verify**, which is rejected.
3. Press **Operator tries to read source**, which is denied. Press **Rotate master key**, **Show audit log**, **Edit a copy of the log** and **Destroy job key**.
4. Under "Attack it yourself", press **Run it** to try your own input on a function.
5. Press **Run air-gapped (no model)** for a hunt with no model call, then **Run eval**.

## What it does

One page with these parts.

| Part | What it does |
|---|---|
| Hunt | Examines each function and marks it confirmed, dismissed or clean |
| Signed report | Puts the confirmed findings in a signed list in the OSV format |
| Customer code stays sealed | Shows the encrypted copy, key rotation, key destruction and the audit log |
| Attack it yourself | Runs your input against one function |
| Does proof remove noise? | Compares a pattern matcher with the matcher plus proof |

## How the AI is kept honest

- **Code decides what counts.** A finding is confirmed when running the input makes the check for that weakness fire. Limit: the checks cover five kinds of weakness in a small stand-in world.
- **The model only proposes inputs.** If its input proves nothing, a built-in list of attacks is tried, and the page says which one worked. Limit: with no model, the list is all there is.
- **The stored source is encrypted for each job.** Each job has its own data key, wrapped by a master key that can be rotated. Limit: findings hold plain copies for display until the job key is destroyed, and whoever has the job id can read them.
- **An edited log shows.** Each entry's hash takes in the hash of the one before it. Limit: nothing signs the chain, so entries removed from the end, or an edit with the later hashes worked out again, are not noticed.

![The audit log with a broken chain in an edited copy](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sealed-code-vuln-hunter/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go HTTP server]
  S --> V[vault: encrypted source]
  V --> H[hunt]
  H -->|optional| M[model gateway]
  H --> T[target: run the input]
  H --> R[report: signed records]
  S --> A[audit: hash chain]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library only, with the page built into the binary |
| Encryption and signing | Go `crypto` packages: envelope encryption and Ed25519 |
| Model | A chat completion endpoint when set, otherwise the built-in list |
| Tests | Go tests and a labelled set of eight functions |

## Run it

Needs Go 1.22 or newer. Run from this folder. No model is needed.

```bash
go test ./...
go run ./cmd/hunter eval
go run ./cmd/hunter   # http://localhost:8080
```

## Technical details

- **Scope:** it hunts in the bundled sample, not in uploaded code. Running a stranger's code needs a real isolation boundary, which this app does not have.
- **Fixes:** they are written in advance and checked by replaying the attack against the fixed function. The model does not write them.
- **Keys:** the master keys live in memory and stand in for a key service. Jobs and signing keys are lost on restart, and the newest 50 jobs are kept.
- **Model:** set `LLM_GATEWAY_URL` to add one, and `LLM_MODEL` when the endpoint needs a name. The app sends no key. The source of a flagged function is sent there, with a caller address.
- **Limits:** four hunts run at a time. Your own input can be up to 500 bytes.
- **Privacy:** there is no sign-in.
