# Signing key lease broker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://signing-key-lease-broker.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Servers that hold a signing key can leak it. This broker keeps the key itself, gives a
service a short lease, signs on its behalf, logs the use, and rehearses a compromised host.

**Live demo: [signing-key-lease-broker.demo.tanglement.ai](https://signing-key-lease-broker.demo.tanglement.ai)**

The hosts, services, keys and people are all invented.

![The revoke drill result with its checks, above the leases and keys](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signing-key-lease-broker/docs/main.webp)

## Try it

1. On a fresh page, press **1. A transaction sender asks to sign**. It asks for an hour, gets 300 seconds, and receives a signature.
2. Press **2. The public RPC node asks for the same key**. Refused: that key is not reachable from the public network segment.
3. Press **3. Release key: needs a second person**. Approve as the runner's owner and it is refused. Approve as security and a lease is granted.
4. Press **4. Run the revoke drill**, which treats one host as compromised. Five checks appear. Then press **Write the note for leadership**.
5. Press **5. Edit the log**. One entry in a copy of the log is changed, and verification names it.

## What it does

| Part | What it does |
|---|---|
| Leases | The latest leases, live or not, each with a sign button |
| Keys and who may use them | Each key, the services with its role, and its longest lease |
| Ask for a lease yourself | Pick a service and a key and see the decision |
| Drill another host | Run the revoke drill against a chosen service |
| Decision checks | A score for access decisions, lease caps, quarantine and drills |
| Use log | The latest log entries, newest first |

## How the AI is kept honest

- **The model does not decide access.** Code grants, refuses and revokes from a policy file. The model only rewords the drill note. Limit: the code trusts the service and approver names sent to it.
- **The model's note is checked.** It is replaced by the written one if it drops the host name, lacks the text drill or exercise, adds a run of digits the written note lacks, or matches a listed overclaim phrase. Limit: numbers written as words and other false claims can pass.
- **A lease is capped and tied to one service.** The fee key gives at most 300 seconds, and another service's attempt to use the lease is refused. Limit: time is simulated. It moves with log entries and test requests, not with the clock on the wall.
- **The drill tests its own work.** It quarantines the host, revokes leases, rotates the keys that host's role can use, and then runs checks on the result. Limit: some drills run fewer than five checks.
- **A change to a logged field is caught.** Each entry stores the hash of the one before, and the latest hash is held apart. Limit: both live in the same server memory.

![The log check failing after one entry was changed to blame another service](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signing-key-lease-broker/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> K[Broker: leases, signing, drill]
  P[policy.json] --> K
  K --> L[(Hash-chained log in memory)]
  A -->|drill note| G[Chat-completions gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Policy | A JSON file of services, keys, lease caps and approvers |
| Signing | HMAC signatures, keys random and in memory |
| Model | Optional, rewords the drill note through a gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and bash.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/signing-key-lease-broker
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Open http://127.0.0.1:8072. To let a model word the note, set `LLM_GATEWAY_URL` before serving. The request carries no API key and no model name, so the gateway must supply them. Without it, code writes the note.

## Technical details

- **State:** each open page gets its own broker in memory at its first button press. Old ones are dropped to make room, and one whose log passes 400 entries starts afresh.
- **Privacy:** nothing asks who you are. With a gateway set, the drill facts and the address your request reports go to it.
- **Drill effect:** leases on the reached keys are revoked for other holders too, and those keys get new versions.
- **Limits:** no HSM or KMS, no real blockchain signatures, no workload authentication and no storage on disk.
- **Tests:** the labelled checks cover each service against each key, lease caps, quarantine and drills.
