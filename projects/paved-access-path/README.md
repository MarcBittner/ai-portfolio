# Short-lived access to databases without waiting on a ticket

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://paved-access-path-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Engineers need to reach databases and clusters. When that takes a ticket, people keep shared passwords and keys that do not expire. This app hands out access that runs out by itself, within written rules, and walks teams off old secrets without cutting off the programs that use them.

**Live demo: [paved-access-path-demo.tanglement.dev](https://paved-access-path-demo.tanglement.dev)**

The people, services and data are invented, and visitors share one copy.

![Access requests and the retirement of old secrets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paved-access-path/docs/main.webp)

## Try it

Press **Reset demo** first. These steps assume nobody else is using the page.

1. Press **Get access** for maya and the read only database. The lease reads active and has its own credential. Press **Connect**.
2. Press **Skip 61 minutes**, then **Connect** on the same lease. It is refused because it has expired.
3. Set **Resource** to the write database and press **Get access**. With **Approver** set to maya, press **Approve**: refused. Set it to theo and press **Approve**: the credential is issued.
4. In the order-api row press **Add new path**, then **Revoke old secret**. It is refused and names the two callers still on the password.
5. Press **Move next caller** twice, then **Revoke old secret**. The chip for leaked static password reads closed.

## What it does

| Part | What it does |
|---|---|
| Get access | Asks for a database or cluster for a set number of minutes |
| Leases | Shows each credential with its state, and connects, approves or revokes |
| Retire long-lived secrets | Moves each service in three stages and shows example Terraform |
| Audit log | Lists recent events, each with a hash |

## Why it is built this way

- **Access within the rules needs no ticket.** Only write access waits, for another person on the owning team. The limit: there is no sign-in, so you pick who you are, including the approver, and the demo stops at 200 leases until a reset.
- **A lease runs out on its own.** Connecting after the time is up is refused, and a cluster certificate is verified again on connect. The limit: connecting is by lease number here, and no real database or cluster checks the credential.
- **The old secret stays until callers have moved.** Once the new path exists, revoking is refused while a caller has not moved, and the message names those left. The limit: moving a caller only marks it as moved.
- **The log is chained by hashes.** Each entry is hashed together with the one before, so changing an old entry's text breaks the match. The limit: someone who can edit can also rehash, so this is not proof against tampering.

![A refused revoke that names the callers still on the password](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paved-access-path/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Go server]
  S --> P[broker: rules, leases, log]
  P --> C[ca: certificates]
  S --> M[migrate: stages and example text]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | HTML and plain JavaScript built into the program with `embed` |
| Certificates | X.509 from a certificate authority made at start and at each reset, with a SPIFFE identity |

## Run it

Needs Go 1.22 or newer.

```bash
go test ./...
go run .   # then open http://localhost:8080
```

`PORT` changes the port.

## Technical details

- **Rules:** a request needs a reason, the engineer must be on the team that owns the resource, and the time limit is 60 minutes for read, 30 for write and 45 for the cluster.
- **Credentials:** a database lease gets a random password, a cluster lease a client certificate.
- **Exposure classes:** a class such as a shared account counts as closed when no service still has it.
- **Terraform:** example text for Vault and AWS IAM. It is not applied.
- **State:** held in memory and lost on restart.
- **Not included:** sign-in, a real Vault or cluster, and stored state. The clock button moves time for each visitor.
