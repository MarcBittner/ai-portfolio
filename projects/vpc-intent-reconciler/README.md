# vpc-intent-reconciler

![the reconciliation plan, with one blocked peering](docs/screenshot.png)

A small multi-tenant cloud-networking control plane. You describe the network you want (VPCs, subnets, security-group rules, VPC peerings, BGP sessions). The reconciler compares it with what the network actually looks like, lists the drift, applies the safe fixes and refuses the unsafe ones. A model turns plain-English change requests into one checked change line, and a validator, not the model, decides whether it is allowed.

**Live:** https://vpc-intent-reconciler.demo.tanglement.ai · all data is generated and fictional.

## Try this (about three minutes)

1. **Plan.** Press "Plan reconciliation". Seven actions appear: a rule someone added by hand is deleted, an orphan subnet is deleted, a missing subnet, rule and peering are created, a BGP session that leaks another tenant's prefix is corrected. One action is blocked: a peering between two tenants that only one of them approved.
2. **Apply.** Press "Apply unblocked actions". Six are applied and the re-plan shows zero applicable and the one blocked item. The reachability table shows who can talk to whom before and after. Peering is not transitive, and the blocked peering stays closed.
3. **Change requests.** Press "Open SSH on the bastion to everyone". The model writes `ALLOW bastion-sg tcp 22 FROM 0.0.0.0/0`, and the validator blocks it as an admin port open to the internet. Press "Expose http on the web group to the internet": approved. Accept it, press Plan, and the new rule appears as a create.
4. **Other refusals.** "Peer our dev vpc with globex" is blocked because the other tenant has not approved. "Advertise 10.9.0.0/16 over the edge session" is blocked because acme does not own that prefix.
5. **Explain.** Ask the model to explain the plan. The page says which model answered and that its text is narration only.
6. **Eval.** Press "Run the eval" for the per-class score table.

## Why it is built this way

- Code decides, the model translates. Diff, ordering, invariants and reachability are plain Go with tests. The model's only job is one line in a five-verb grammar.
- A model line is used only if it parses, names resources that exist, and its verb agrees with the keyword reading of the request. Otherwise the offline rule parser is used and the page says so. The shared fallback model is small (about 1.5B parameters), so this check is real: it is shown on the page, not hidden.
- Desired state is declarative and the fabric is simulated in memory, so a plan can be computed and applied again and again to the same result. The second apply is a no-op.
- Unsafe items are blocked, not silently dropped: the plan still lists them with the reason.
- The Go standard library only: no framework, no database, a 64 MB container.

## Run it locally

```bash
cd projects/vpc-intent-reconciler
go run ./cmd/vpcd            # http://127.0.0.1:8080
go run ./cmd/vpcd eval       # score table, exit 1 if a case fails
go test ./...
```

Set `LLM_GATEWAY_URL` to turn on the model. Without it the rule parser does the translation and the explain button is hidden.

## Technical details

- **State model.** Every resource is `{kind, id, attrs}` with string attributes, keyed `kind/id`. Kinds: `vpc`, `subnet`, `peering`, `rule`, `bgp`. One diff, one patch language and one UI table serve all of them.
- **Diff.** Deletes of resources not in the intent (reverse dependency order), then creates and updates (VPC, subnet, peering, rule, BGP). An update lists the changed attributes.
- **Invariants** (`internal/core/invariants.go`): `CIDR_OVERLAP` inside a routing domain, `SUBNET_OUTSIDE_VPC`, `SUBNET_OVERLAP`, `OPEN_ADMIN_PORT` (22, 3389, 5432, 3306, 6379, 27017 from `/0`), `OPEN_ANY`, `PEER_UNAPPROVED` (cross-tenant needs both tenants), `PEER_OVERLAP`, `BAD_ASN` (private ranges only), `PREFIX_LIMIT`, `PREFIX_NOT_OWNED` (a session may only advertise prefixes inside its own tenant's VPC space), `UNKNOWN_VPC`, `BAD_CIDR`. A create or update that violates one is blocked.
- **Change language.** `ALLOW|REVOKE <sg> tcp <port> FROM <cidr>`, `PEER <vpc> <vpc>`, `ADVERTISE <bgp> <cidr>`, `NONE`. A change is judged against a copy of the intent and only the violations it introduces count, so old problems are not blamed on a new request.
- **Model path.** `POST {LLM_GATEWAY_URL}/v1/chat/completions` with the visitor address as `x-visitor-id`, `max_tokens` 40 for the translation and 60 for the explanation. The tier and label returned by the gateway are shown. A 429 is reported, not retried.
- **API.** `GET /health`, `GET /api/seed`, `GET /api/eval`, `POST /api/plan|apply|change|explain`. The browser holds the state and sends it with each call; the server keeps nothing.
- **Eval.** 14 hand-labelled change lines (verdict and violation code) and 8 phrases for the rule parser. It scores the code paths only; the model translation is not in the score.
- **Limits.** The fabric is a simulation: there is no real data plane, no VXLAN/EVPN, no route computation beyond peering reachability. Request bodies are capped at 128 KB and 200 resources.
- **Deploy.** Multi-stage Dockerfile to a distroless static image, listens on `$PORT`, read-only root filesystem, `oracle.conf` sets 64 MB.
