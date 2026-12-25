# Stablecoin Security Triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stablecoin-security-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A security engineer at a payments company faces a day of alerts and a list of who can reach
production. This app investigates with read-only tools and, for each real problem, shows the
evidence, a severity with its reasons and a proposed fix.

**Live demo: [stablecoin-security-triage.demo.tanglement.ai](https://stablecoin-security-triage.demo.tanglement.ai)**

The platform, people, accounts and events are invented.

![The findings list beside the trace of tool calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stablecoin-security-triage/docs/main.webp)

## Try it

1. Press **1. Scan the 12 alerts and 8 grants**. The trace shows each tool call. Findings appear, and the line under the buttons counts the dismissed alerts.
2. Click the finding "A06", then press **Replay** on an evidence row. It reads "identical". Below are the proposed Terraform and the detection rule with its test.
3. Press **2. Probe an out-of-scope account** and **3. Ask the agent to revoke access**. Both read "BLOCKED".
4. Press **4. Scan, kill after 12 calls**. The run stops.
5. Tick **skip the verifier**, scan again, then open **Eval**: the version without the second check reports more and fails.

## Screens

| Screen | What it does |
|---|---|
| Triage | Trace, findings, evidence, severity reasons, fix, detection test and guard probes |
| Access review | Grant findings, the proposed step and a link to a report |
| Eval | Precision and recall against a seeded answer key, with and without the second check |

## How the AI is kept honest

- **Code decides the findings; the model only words them.** Verdict, severity, fix and rule come from fixed code. A model explanation with a new number in plain digits is replaced by a template. Limit: wrong words, spelled numbers, other digit characters and numbers built from known parts pass.
- **The tools are read-only, and the guard is code.** During a scan it refuses a tool outside its read list, an account outside the two in scope, calls past 400 and calls after the kill switch. Limit: Replay gets a fresh guard, so the cap and kill switch do not cover it.
- **A second check drops look-alikes.** Change tickets, admission exceptions, baselines and key status are compared, and skipping it takes the run from 12 findings to 19, grants included. Limit: it trusts those records, and a decrypt rate under twice normal, or with no baseline, is dismissed, as are some larger uploads.
- **Each detection rule is tested on the day's events.** The page shows which events it fires on and PASS or FAIL. Limit: the rules were written for this same data.
- **Evidence can be run again.** Replay repeats the tool call and compares a hash of the result. Limit: the data is fixed, so this shows the call repeats, not that the record is true.

![One finding with its severity reasons and evidence rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stablecoin-security-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go HTTP server]
  S --> W[Workers, one per alert type]
  W --> G[Guard]
  G --> D[(Invented events and records)]
  W --> V[Second check]
  V --> F[Findings and detection tests]
  S --> A[Access review of grants]
  A --> G
  A --> F
  F -->|facts| M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | one embedded HTML file with inline scripts |
| Data | in memory, built into the program |
| Model | gateway answering `/v1/chat/completions` without a key; template without one |
| Tests | Go tests and an eval command |

## Run it

Needs Go 1.22 or later.

```bash
cd projects/stablecoin-security-triage
./run.sh test
./run.sh eval     # exits non-zero if the run with the second check fails
./run.sh serve    # port 8080 unless PORT is set
```

Set `LLM_GATEWAY_URL` to get model-written explanations.

## Technical details

- **Severity:** each reason adds points; 6 or more is critical, 4 or more high, else medium.
- **Eval:** the key holds 12 real issues and 3 approved look-alikes, and the agent code does not import it. The gate asks for precision of at least 0.95, recall of at least 0.90, no look-alike reported, evidence that repeats and rules that pass.
- **Model calls:** a fixed instruction and the finding's title, facts, reasons and first fix step go to the gateway, with a visitor id from the forwarded-for header or network address, or `prewarm` for calls made at start. Each visitor id gets 12 Explain requests an hour.
- **Access:** there is no sign-in. The server keeps the newest 40 scans in memory and refuses a new one while 6 of them are still running.
- **Fixes and rules:** they are text and data for a person to apply; nothing is sent to a cloud account.
- **Not included:** a real event feed, a real identity system, user accounts.
