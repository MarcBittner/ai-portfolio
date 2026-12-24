# Stolen Key Loss Map

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stolen-key-loss-map-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Rust](https://img.shields.io/badge/Rust-000000?logo=rust&logoColor=white)](https://www.rust-lang.org/)
[![Tokio](https://img.shields.io/badge/Tokio-async-463c36)](https://tokio.rs/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A small company issues digital tokens, each backed by a real bond, and a handful of keys control them.
This app answers what a thief could take with one stolen key before an alarm stops it, and whether a
change to the cloud setup has quietly made that worse.

**Live demo: [stolen-key-loss-map-demo.tanglement.dev](https://stolen-key-loss-map-demo.tanglement.dev)**

The issuer, the names and all amounts are invented.

![The answer for eight keys: two should be needed, one is enough](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stolen-key-loss-map/docs/main.webp)

## Try it

1. Press **Show me the theft**. The operations key alone costs 1,485,000. Each step has its hour, the rule that allowed it and the loss so far.
2. Press **Run it on the live system**. A thief process gets the stolen key file and does those steps against running services. About 50 seconds later **Computed loss** and **Measured loss** both read 1,485,000.
3. Press **Give the second signature to the treasury**. The headline now says that two keys are needed. Press **Run it on the live system** again: step 3 is refused, in the ledger's own words.
4. Under **Changes from agents**, press **Check** on each of the five changes. Three are blocked, one needs a person, one passes.
5. Under **The log of the signing service**, press **Change one old line**. The check names the line.

## What it does

| Part | What it does |
|---|---|
| Each key alone | Who holds a key, who else can sign with it, the largest loss, and what ends the theft |
| Two keys together | The largest loss for every pair; press a number to see the attack |
| On the live system | Runs the attack against four services and compares the two losses |
| Fix the design | One changed line in Terraform, and the new answer |
| Changes from agents | Five pull requests, each with a decision and JSON an agent can read |
| The log of the signing service | A chain of hashes, and its limits |
| Describe your own keys | The same answer for a file you type in |

## Why it is built this way

- **The model is tested against a running system.** A model can be wrong. In CI, every attack found for one and two keys runs on the real services and must cost exactly the computed amount, and 3,000 random attacks may never do better.
- **The Terraform plan decides who holds a key.** A design can say that two people sign while both signatures come from one key. The plan shows that, and also who can reach a key through another role.
- **The gate has one rule.** No change may lower the number of keys a thief needs, or raise what one key can cost, without a person agreeing.
- **What is not understood counts for the thief.** An unknown condition in a cloud policy is read as allowed, and the page lists it.
- **No language model is asked.** This answer has to be the same every time.

![The computed loss next to the loss measured on the running services](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stolen-key-loss-map/docs/live.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[Web server]
  A[lossmap check in CI] --> S[Search]
  W --> S
  D[Description file] --> S
  P[Terraform plan] --> S
  W -->|starts for one visitor| T[Thief]
  T -->|stolen key| L[Ledger]
  H[Watcher] -->|asks for a signature| G[Signer]
  H -->|compares, pauses| L
  H -->|reads bonds held| C[Custodian]
  G -->|last hash of the log| C
```

## Stack

| Layer | Choice |
|---|---|
| Search and gate | Rust, no input or output in the `core` crate |
| Services and web | Rust, Tokio, Axum, ed25519 signatures |
| Page | React, TypeScript, Vite |
| Cloud input | Terraform plan JSON for KMS keys and IAM roles |
| Tests | Cargo, Vitest |

## Run it

Needs Docker.

```bash
docker build -t stolen-key-loss-map .
docker run -p 8080:8080 stolen-key-loss-map
```

## Technical details

- **Gate:** `lossmap check --base main` compares `lossmap.toml` and `plan.json` with the base. Exit code 0 passes, 1 needs a person, 2 is blocked. `examples/gate.yml` is a workflow to start from; it has not been run against a cloud account.
- **Live systems:** the ledger stands in for a token contract, the signer for a cloud key service. One hour runs as one second. At most four run at once, for five minutes each. One that nobody watches gives its place to the next visitor.
- **Privacy:** a description is searched and forgotten. Text that looks like a real key is refused.
- **Model:** [docs/MODEL.md](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/stolen-key-loss-map/docs/MODEL.md) has the moves, the reasons for each shortcut and six small systems worked out by hand. [docs/IAM.md](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/stolen-key-loss-map/docs/IAM.md) has the cloud rules that are read and those that are not.
- **Data:** Terraform made the plans in `sample/`, offline, from the files next to them.
- **Tests:** the hand-worked systems, the search against a plain one without shortcuts, the five changes, cloud rules, signatures, the log, oversized input, and a ledger broken on purpose, which the comparison must notice.
- **Limits:** the result holds within the description, up to 72 hours, for one and two keys. Faults in contract code and a dishonest custodian are not covered.
- **Not included:** a chain, wallets, sign-in, other clouds, alert channels.
