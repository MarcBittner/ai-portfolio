# vpc-ml-stack-installer

Install an ML serving stack into a customer's own cloud account, and keep it the way it was approved. The app checks a fresh account against policy, plans the stack in four layers (compute, open-source ML components, integrations, model services), installs it after a named approval, and runs a controller that notices hand edits and lost GPU nodes and puts things back. A health report says what state it is in, and a language model words the note to the customer.

**Live:** https://vpc-ml-stack-installer.demo.tanglement.ai. The accounts are synthetic and no cloud is touched.

![The account check, before any fixes](docs/screenshot.png)

## Try it in three minutes

1. The page opens on a **fresh account**: all seven policy checks fail, each with the fix and who has to make it. One private zone, no route to the image registry, 4 GPUs of quota for 12 needed, wildcard permissions, a public model endpoint, plain text allowed in the mesh.
2. Press **Apply every fix and check again**. All seven pass and the plan can be approved.
3. Press **Approve and install**. Resources come up in dependency order and the health report turns healthy.
4. Press **Turn off mutual TLS**, then **Run the controller**: the drift is found and reverted. Press **Lose a GPU node** to see which model drops replicas, then run the controller again.
5. Press **Write the note to the customer**. The label under it says whether a model or the built-in template wrote it.
6. **Run the eval** breaks each check and each fault one at a time.

## Why it is built this way

- **Checks come before the install.** Anything a customer's security team would reject is found while it is still a short list, not a half-built cluster.
- **Approval is bound to a plan hash.** What was reviewed is what gets installed; an edited account has to be checked again.
- **A controller, not a script.** The approved spec stays the source of truth. Reconcile runs until a pass changes nothing, so running it twice is safe.
- **Code decides, the model narrates.** The note is shown only if every number and event it cites came from the code.

## Run it

```bash
cd projects/vpc-ml-stack-installer
go run .            # open http://127.0.0.1:8080
go test ./...
go run . eval
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to have a model write the note. Without it the template is used.

## Technical details

Go, standard library only, one static binary in a distroless image.

| Path | What it does |
| --- | --- |
| `internal/stack/account.go` | account document, seven policy checks, fixes, the plan |
| `internal/stack/controller.go` | approval gate, reconcile loop, fault injection, health |
| `internal/stack/eval.go` | the labelled cases |
| `internal/llm` | gateway call and the check on what comes back |
| `internal/server` | HTTP API |

The cluster is simulated in memory: the Terraform, Helm and `InferenceService` entries are a plan, not applied code. A real version would run the controller against the Kubernetes API with the spec as a custom resource, and read drift from the cloud provider and the cluster instead of from a button.
