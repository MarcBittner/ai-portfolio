# agent-deploy-delivery-console

The console a forward-deployed engineer would use when AI agents do the building. Three customers are in flight. For each one, agents read the call notes and the repository, write the Dockerfile, the infrastructure code and the pipeline, build it, and deploy into the customer's own (simulated) AWS account. You steer: you review every artefact against a checklist, unblock an agent that is stuck, approve the apply, and read the smoke test afterwards.

**Live:** https://agent-deploy-delivery-console.demo.tanglement.ai · fictional customers, simulated cloud accounts, nothing is real.

## Try this (about 3 minutes)

1. Press **1. Portfolio of outcomes**. Three customers, each with a bar from intake to smoke test, and where each one stands.
2. Press **2. Marlow: clean rollout to live**. The plan lists risks with the sentence or `file:line` they came from. Every review check passes, you approve, the apply runs, the smoke checks pass.
3. Press **3. Quill: the agent gets stuck**. The first build is rejected by the customer's private package registry. The agent's only other idea (put the token in an `ARG`) is blocked by the checklist because it would leave the token in an image layer. The agent says it is stuck and stops. Apply is not offered.
4. Press **4. Quill: unblock it and ship**. A hint (use a BuildKit secret mount) gives the agent a new approach; the checks pass; you approve; it goes live. Tick the model box first to have a free hosted model suggest the hint: it picks from three options and the code rejects the unsafe ones.
5. Press **5. Tidewater: live, smoke test fails**. Every check passes and the apply succeeds, yet the customer's shared load balancer probes `/health` and the app serves `/healthz`. The page names the cause, quotes the call note that warned about it, and proposes a fix.
6. Press **6. Tidewater: approve the fix**. The fix is a code change, so the plan hash changes and the earlier approval no longer counts. You approve the new plan and the smoke checks pass.
7. Press **7. Show the eval**. Nineteen one-line breakages, each of which the checklist must catch, with a count of artefacts wrongly marked ready (it must be 0).

Type your own hint in step 3 ("try harder" leaves the agent stuck).

## Why it is built this way

- **The agent acts, the engineer decides.** The agent's playbook is a short list of strategies. When it runs out it says so instead of looping, and only your hint adds a strategy.
- **Nothing is ready without passing the checklist.** Nineteen deterministic checks cover the image, the infrastructure code and the pipeline. A failing artefact is shown but never offered for apply.
- **The server holds the gates.** Apply needs a named approver and the hash of the exact plan that was approved; change the plan and the approval is void.
- **The smoke test is the safety net.** Some things cannot be seen from the artefacts (a target group owned by the customer). The smoke checks and a diagnosis catch them after the apply.
- **A model may suggest or word, never decide.** Its hint must be the safe option; its update may not invent a number; its explanation must name the cause. Otherwise the page falls back to rules and says so.

## Run locally

```bash
cd projects/agent-deploy-delivery-console
./run.sh setup
./run.sh serve     # http://127.0.0.1:8023
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; a single static page, no build step; no database. The service is stateless: the page keeps hints, patches and the approval, and each request recomputes the whole run, so a given input always gives the same result. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `facts.py`: reads call notes (region, copies, cost center, approval, the customer's health path and target group) and the repository (stack, listen port, routes, secret-looking environment variables, private registry), each with its source note or `file:line`. `plan.py`: tasks and risks from those facts.
- `gen.py`: Dockerfile per stack and strategy (`plain`, `arg_token`, `secret_mount`), ECS Fargate Terraform, a GitHub Actions workflow with an OIDC role and a gated apply, and a simulated build that fails on a missing `COPY` source or an unauthenticated private registry.
- `checks.py`: 19 checks (D1-D6, T1-T10, W1-W3) over the generated text, each with the line it looked at. `deploy.py`: plan and hash, simulated apply, four smoke checks, six failure signatures with a fix; the one code fix is an alias route.
- `explain.py` and `llm.py`: shared free LLM gateway (`LLM_GATEWAY_URL`); the tier is labelled; on the CPU fallback prompts are kept to a few dozen tokens.
- `evaluate.py`: facts (21 labelled fields), the 19 mutations, 10 labelled smoke logs, five agent cases (stuck, unblocked, unsafe hint, gibberish hint, clean customer) and three gate cases. Cases are written alongside the rules, so this is a regression guard, not a benchmark.
- Limits: the cloud, the build and the apply are simulations; the checks read text with patterns, not a Terraform parser; the agent's policy is rules, which keeps it reproducible and is why it can honestly say "stuck".
