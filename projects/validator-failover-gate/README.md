# Validator Failover Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://validator-failover-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A blockchain validator goes silent at night. Start its standby too early and two machines sign with one
key, which the network punishes for good. This app reads the evidence and says whether the standby may start, and from which block.

**Live demo: [validator-failover-gate-demo.tanglement.dev](https://validator-failover-gate-demo.tanglement.dev)**

The chain, the validators and the incidents are invented.

![A silent validator, the verdict and what each piece of evidence proves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/validator-failover-gate/docs/screenshot.png)

## Try it

1. It opens on **validator-03**: **Do not start the standby**. Its host is cut off but can still renew its signing lease.
2. Under **Rehearsal**, press the red plan **Start the standby now**. It ends in a double sign at 30 of 30 moments. Below are the two votes. Both copies agree for 2 blocks first.
3. Press **Close lease renewals**. The answer becomes **Not before 03:19:22**: last renewal plus 300 seconds, plus 10 for clock difference. The wait uses 146 of the 4,787 blocks left before the downtime jail.
4. Press **Go to 03:19:22**. The answer is **Start the standby, from block 4,121,025**. Press **Write the takeover script** to get the shell script.
5. Open **validator-11**. The chain has halted and needs this vote. Press **Read the file from the old disk** and the standby may start from that last vote.

## What it does

| Part | What it does |
|---|---|
| Incidents | Five: cut off, key grant revoked, chain halted, host gone, standby firmware too old |
| Verdict | Start, wait or do not start, with both slashing costs and the blocks left before jail |
| What you can do | The next steps with their commands. They only change this page's evidence |
| What the evidence proves | Six checks: what each source says and why that is or is not proof |
| Rehearsal | Each plan, tried at 30 moments, with the first proposal on time and late |
| Takeover script | A shell script that checks the old signer again before it acts, and will not overwrite an old start state |
| Evidence | The raw artefacts. Edit them, paste your own, or load a file |

## Why it is built this way

- **Silence is not proof.** An unreachable pod may still sign, and `stopping` is not `stopped`. What counts is a host that is off, or a closed lease that the signer itself obeys. If another machine holds the lease, or the chain shows a newer signature, the gate stays shut.
- **A revoked key grant is not a stop.** A key service checks when it hands the key out. The old host still has it in memory, so **validator-07** stays blocked until its host is off.
- **The start height is part of the answer.** The old signer can be one block above the chain, so the standby starts two above, plus the blocks the sentries may not have seen yet. If the chain has stopped, it needs the old host's state file and consensus log.
- **The simulated chain does not use the gate's rules.** It runs voting rounds with two copies of one key. A test walks 150 random paths through four of the incidents: an open gate must lead to no double sign.
- **Unreadable or old evidence is no proof.** A broken artefact proves nothing, and the table says why. Chain readings older than 120 seconds do not count. An old host reading does, so the script asks for the host's state again.

![Five plans rehearsed, and the two votes that conflict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/validator-failover-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser, holds the evidence] -->|whole bundle| A[FastAPI]
  A --> E[Evidence readers] --> G[Gate]
  S[SEV-SNP report check] --> G
  G --> V[Verdict and next steps]
  G --> R[Rehearsal chain]
  G --> T[Takeover script]
```

## Stack

| Layer | Choice |
|---|---|
| Rules, rehearsal, API | Python 3.11, FastAPI, Pydantic |
| Signatures | `cryptography`: Ed25519 votes, ECDSA P-384 attestation reports |
| Page | HTML, CSS and JavaScript modules, no build step |
| Output | Bash, using `aws`, `kubectl`, `curl` and `python3` |
| Tests | pytest, Ruff |

## Run it

Needs Docker. The tests need Python 3.11 or newer.

```bash
docker build -t validator-failover-gate .
docker run -p 8080:8080 validator-failover-gate   # http://localhost:8080

python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **Privacy:** the server does not store evidence. Each request carries it (300 KB at most).
- **Artefacts:** `kubectl` JSON, `aws ec2 describe-instance-status`, node `/status` and `/metrics`, slashing parameters, `priv_validator_state.json` and a binary attestation report as hex. Field names follow CometBFT. The lease record and release policy are this demo's own formats.
- **Attestation:** signature, image, firmware levels, debug bit, privilege level and nonce are checked against a pinned chip key. Sample reports are signed with an invented key in the code. The vendor's certificate chain is not checked.
- **Tests:** the expected times, budgets and heights are worked out by hand. The script runs against stand-ins for `aws`, `kubectl` and `curl`, not yet against a real cluster.
- **Limits:** the rehearsal chain is simplified: equal proposer turns, and text votes instead of the real wire format. Gossip and other faults are not modelled.
- **Not included:** sign-in, live cloud or chain connections, key storage.
