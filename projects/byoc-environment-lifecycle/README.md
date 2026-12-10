# byoc-environment-lifecycle

Onboard an enterprise customer's environment the same way every time. Paste the notes from a technical discovery call and you get one plan built only from standard Terraform modules and Helm charts, for a dedicated deployment in the customer's own AWS or GCP account or for a tenant on a shared platform. Then provision it, upgrade Kubernetes, watch a bad upgrade roll itself back, and retire it. Code decides what is allowed; a language model writes the note to the customer.

**Live:** https://byoc-environment-lifecycle.demo.tanglement.ai. The customers are synthetic and no cloud account is touched.

![A request that breaks the rules is blocked](docs/screenshot.png)

## Try it in three minutes

1. The page opens on a **bank** that wants a dedicated deployment in its own AWS account. Each field that was read shows the sentence it came from. The plan lists nine modules in order, with only this customer's variables changed: regulated data gets a customer-managed key and a year of audit retention.
2. Under **Decisions**, private connectivity and audit export are already standard options. The cost report nobody has built yet is marked as new platform work, not a one-off for this customer.
3. Type your name and press **Approve and provision**. Every step is written to a hash-chained audit trail.
4. Press **Upgrade (inject a failure)**. The health probe fails part way through the node rollover, the rollout stops and the node pool rolls back. Press **Draft the root-cause note**.
5. Press **Upgrade** to retry cleanly, then **Decommission**: a final backup, then modules removed in reverse order.
6. Pick the **hospital group**: EU data in a US region and a request for permanent admin access. Both are blocked with the answer to give, and nothing can be applied.
7. The **Eval** tab shows the intake and guardrail checks against labelled notes.

## Why it is built this way

- One module set for every customer. Differences are variables. Anything the modules cannot express is surfaced as a feature to build once.
- Guardrails are part of the platform: no public data plane, no standing vendor access, audit logging that cannot be switched off.
- Approval is bound to a plan hash, so what was reviewed is what gets applied.
- Rollback is honest: a managed control plane cannot be downgraded, so the node pool goes back and the control plane stays one minor ahead.
- The model never decides. Its note is shown only if every number in it appears in facts the code computed; otherwise a template is shown and labelled.

## Run it

```bash
cd projects/byoc-environment-lifecycle
go run ./cmd/envctl                 # open http://127.0.0.1:8080
echo "BYOC on AWS in us-east-1, 900 rps." | go run ./cmd/envctl plan
go run ./cmd/envctl eval
go test -race ./...
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes.

## Technical details

- **Stack.** Go 1.22, standard library only, one static page, a distroless container.
- **Intake** (`internal/env/spec.go`). Text rules read cloud, deployment model, region, residency, compliance, Kubernetes version, peak load and GPU need, keeping the source sentence. Requests are sorted into refused, covered by a module option, or new feature.
- **Plan** (`internal/env/plan.go`). Module list and variables, one node per 500 peak requests a second (minimum three), and blocking findings: missing input, region not on that cloud, residency, customer keys on a shared tenant, and the refused requests. The plan hash covers the spec and modules.
- **Lifecycle** (`internal/fleet`). Provision, one-minor upgrade with a surge node pool and probe gate, rollback, decommission. The injected failure and its cause are scripted.
- **Eval** (`internal/eval`). Twelve hand-labelled notes, scored per check. They were written alongside the rules, so this is a regression gate, not a measure of accuracy on unseen input.
- **Limits.** Nothing runs Terraform, Helm or a cloud API; the commands shown are what a real runner would execute. Text rules will miss phrasings they have not seen. State is in memory.
