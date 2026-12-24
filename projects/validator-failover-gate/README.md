# Validator Failover Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://validator-failover-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A blockchain validator goes silent at night. Starting its standby quickly looks right, but if the old machine is only
cut off, two machines sign with one key and the network punishes that for good. This app reads the evidence, says
whether the standby may start, and from which block.

**Live demo: [validator-failover-gate-demo.tanglement.dev](https://validator-failover-gate-demo.tanglement.dev)**

The chain, the validators and the incidents are invented.

![A silent validator, the verdict and what each piece of evidence proves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/validator-failover-gate/docs/screenshot.png)

## Try it

1. The page opens on **validator-03**: **Do not start the standby**. Its host is cut off but still renews its signing lease, so there is no end to wait for.
2. Under **Rehearsal**, press the red plan **Start the standby now**. All 30 runs double-sign. Below are the two votes. Both copies agree for a few blocks first, so nothing looks wrong.
3. Press **Close lease renewals**. The answer becomes **Not before 03:19:22**: last renewal, plus 300 seconds, plus 10 seconds of clock difference. The wait uses 146 of 4,787 blocks left before the downtime jail.
4. Press **Go to 03:19:22**. The answer is **Start the standby, from block 4,121,025**. Press **Write the takeover script** to get it as shell.
5. Open **validator-11**. The chain has halted, so the usual skip ahead would wait forever. Press **Read the file from the old disk** and the standby may start from the old host's last vote.

## What it does

| Part | What it does |
|---|---|
| Incidents | Five: cut off, key grant revoked, chain halted, host gone, standby firmware too old |
| Verdict | Start, wait or do not start, with both slashing costs and the blocks left before jail |
| What you can do | The next steps with their commands. Each changes the sample evidence as the command would |
| What the evidence proves | Six checks, each with what the source says and why that is or is not proof |
| Rehearsal | Every plan, run at 30 moments |
| Takeover script | A shell script that checks the old signer again before it acts |
| Evidence | The raw artefacts. Edit them, paste your own, or load a file |

## Why it is built this way

- **Silence is not proof.** An unreachable Kubernetes pod may still sign, and `stopping` is not `stopped`. Only a host that is off, or a closed lease that the signer enforces itself, counts.
- **A revoked key grant is not a stop.** A key service checks when it hands the key out. The key already sits in the old host's memory, so **validator-07** stays blocked until its host is off.
- **The start height is part of the answer.** The old signer can be at most one block above the chain, so the standby starts two above. If the chain needs this vote to move, only the old host's own state file and consensus log will do.
- **The rehearsal does not know the gate.** It runs voting rounds with two copies of one key, each with its own last-vote guard. A test walks 150 random paths through the incidents and requires that an open gate never leads to a double sign.
- **Unreadable evidence never opens the gate.** A broken artefact counts as no proof, and the table says why.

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

Needs Docker, or Python 3.11 for the tests.

```bash
docker build -t validator-failover-gate .
docker run -p 8080:8080 validator-failover-gate   # http://localhost:8080

python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **Privacy:** the server stores nothing. The browser sends the evidence with each request (300 KB at most), so visitors cannot affect each other.
- **Artefacts:** `kubectl` JSON, `aws ec2 describe-instance-status`, node `/status` and `/metrics`, slashing parameters, `priv_validator_state.json` and a binary attestation report as hex. Field names follow CometBFT. The lease record and release policy are this demo's own formats.
- **Attestation:** signature, image, firmware levels, debug bit, privilege level and nonce are checked against a pinned chip key. Sample reports are signed with a key made at start. The vendor's certificate chain is not checked.
- **Tests:** the times, budgets and heights were worked out by hand first. The script runs against stand-ins for `aws`, `kubectl` and `curl`.
- **Limits:** the rehearsal chain is simplified: one round per tick, equal proposer turns, and text votes, not the real wire format. Peers, gossip and other validators' faults are not modelled. The script has not been run against a real cluster.
- **Not included:** sign-in, live cloud or chain connections, key storage.
