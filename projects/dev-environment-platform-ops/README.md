# dev-environment-platform-ops

Platform operations for an internal developer environment: Kubernetes workspaces built from Terraform templates, plus the pipeline that releases the product. It finds what is drifting, failing or wasting money, proposes each fix with the exact numbers, a diff and a blast-radius check, and an AI diagnoses a broken workspace from its provisioning log and Terraform plan. Nothing is applied until a person approves it, and every step is logged.

**Live:** https://dev-environment-platform-ops.demo.tanglement.ai · Synthetic platform, fictional names, counts and prices.

![The advisor on the seeded platform](docs/screenshot.png)

## Try this (about 3 minutes)

1. Press **1. Analyze the platform**. Five findings appear, most urgent first: a cluster version leaving standard support in 38 days, a release workflow with 412-day-old static cloud keys and 14 unsigned artifacts, one template failing 31% of provisions on image pull rate limits, 18 of 22 workspaces running a template version git no longer has, and eight idle data-science workspaces burning $3,024 a month.
2. Press **2. Open the big rebuild**. Reconciling 18 workspaces is **blocked**: the limit is 12 per change. Press Approve to see the refusal; it lands in the audit log. The cluster upgrade is blocked too, because the network add-on is too old for the next version.
3. Press **3. Fix it in safe steps**. A first wave of 9 workspaces with no live session passes. Approve it, then Apply (simulated), and the findings are recomputed. For the cluster, open the upgrade, take the add-on prerequisite first, then the next one, and the upgrade unblocks.
4. Press **4. Diagnose a broken workspace**. Three samples ship: a pull rate limit (the log lines that prove it are quoted by line number), a plan that would replace a home volume and destroy its data, and an out-of-memory crash loop. Paste your own log and plan into the boxes to try yours.
5. Press **5. Show the eval**: per-class precision and recall over generated platforms with injected faults and near-miss negatives, and accuracy over 100 labelled log snippets.

The explanation text can come from a free hosted model or a small CPU model. The page says which one answered, and shows "offline rules" when none did or when its answer used a number the code did not compute.

## Why it is built this way

- **The code decides, the model explains.** Drift counts, idle cost, support dates and the root cause all come from small tested functions. A model reply is kept only if every figure in it appears in the computed facts.
- **Changes are proposals.** Each has a diff, a before and after, and a blast-radius check (change size, live sessions, add-on compatibility, version skew, release in flight). Approve then apply, both audited. Findings are recomputed after each change, so one can unblock another.
- **Diagnosis quotes its evidence.** The cause is chosen by rules over the log, with line numbers, and the Terraform plan is parsed for resources that would be destroyed or replaced.
- **Works offline.** No key is needed; the model is an optional switch.

## Run locally

```bash
cd projects/dev-environment-platform-ops
./run.sh setup
./run.sh demo      # the findings in the terminal
./run.sh serve     # http://127.0.0.1:8022
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database. Platform state is rebuilt from the seed plus the list of applied change ids the page sends, so the server holds only approvals and an audit log per session (300 sessions kept). Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `sim.py`: workspaces carry a template version, idle hours per day and an hourly price. Drift is a version differing from git. Idle waste is idle hours (capped at the autostop threshold when one is set) x price x 30. Failure rate is failed over attempted provisions per template and cause.
- `advise.py`: five detectors (cluster support under 60 days; static keys older than 90 days or unsigned artifacts; a template failing at least 10% with image pull rate limits as the main cause; workspaces off the template's git version; idle compute saving at least $100/month at a 4 hour autostop). `blast()` checks rebuild count against 12, live sessions against 5, version skew to one minor, every add-on against the target version's minimum, the largest node group's share, release in flight and a dry run. A blocked rebuild offers waves; a blocked upgrade offers the first missing add-on. `converge()` applies every passing proposal until none remain.
- `diagnose.py`: five log signatures (pull rate limit, OOM kill, volume quota, IAM denied, network timeout) matched per line, comment lines ignored, the most frequent cause wins with ties broken by rule order; a plan that replaces a stateful resource is flagged as data loss and becomes the cause when the log shows none.
- `explain.py`, `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`), visitor id forwarded; "busy" 429 is retried, hourly or daily limits are final; tiers `fallback` and `offline` are labelled. Number validator: every figure of two or more digits in the reply must occur in the computed facts.
- `evaluate.py`: the seeded platform against its answer key, 60 generated platforms (injected faults at 45% per class, near-miss negatives such as a 9% failure rate, 5-hour idle on a few cheap workspaces, 89-day-old keys, 62-day support window) and 100 labelled log snippets, one in six holding only benign warnings. Gate: precision and recall at least 0.95 per class, at least 90% of platforms converge, diagnosis accuracy at least 0.95. The generators were written alongside the detectors, so this is a regression guard, not a benchmark.
- Limits: a cluster is a version, a node count and add-on versions, not a model of Kubernetes scheduling or Flux reconciliation; idle time is one block per day; the plan parser reads the summary line and `must be replaced` comments only. Real use would feed these from the Terraform state, cluster API and workflow run history.
