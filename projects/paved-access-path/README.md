# paved-access-path

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://paved-access-path-demo.tanglement.dev

![access requests on the left, secret migration on the right](docs/screenshot.png)

Engineers need to reach databases and clusters. When that takes a ticket, people keep shared passwords and keys that never expire. Here an engineer gets a short-lived credential in one click, within a written policy, and teams move services off old secrets without breaking them. The people, services and data are invented.

## Try it

1. Press **Get access** (maya, read only). The lease shows **active** with its own credential. Press **Connect**: maya is connected.
2. Press **Skip 61 minutes**, then **Connect** on the same lease. It is refused because the credential has expired.
3. Set **Resource** to *Orders database, write* and press **Get access**. With **Approver** set to maya, press **Approve**: refused. Set it to theo and press **Approve**: the credential is issued.
4. In the **order-api** row press **Add new path**, then **Revoke old secret**. It is refused and names the two callers still on the password.
5. Press **Move next caller** twice, then **Revoke old secret**. The chip *leaked static password* turns to **closed**. **Reset demo** starts over.

## Why it is built this way

- Access inside policy is issued at once. Only write access waits, for a second person on the owning team. A safe path that is slow does not get used.
- Every refusal says which rule applied and what to do next, so the engineer does not need to ask anyone.
- The old secret cannot be revoked while any caller still uses it. That turns a risky cut-over into three safe steps.
- Progress is counted in exposure classes closed across all services, not in services touched.

## Technical details

- Go 1.22, standard library only. The page is plain HTML and JavaScript embedded in the binary.
- Cluster access is a real X.509 client certificate with a SPIFFE URI, signed by a CA made at start and checked on every connection. Database passwords are random and held by the app; there is no real database.
- The audit log is a hash chain, so an edited entry is detected.
- The Terraform shown is example output for Vault and AWS IAM. It is not applied.
- Tests cover expiry, policy refusals, approval rules, certificate checks, migration order, class counting, log tampering and the HTTP API.
- Not included: sign-in (you choose who you are), a real Vault or Teleport cluster, storage. State resets on restart and visitors share it.

```sh
docker build -t paved-access-path . && docker run -p 8080:8080 paved-access-path
```
