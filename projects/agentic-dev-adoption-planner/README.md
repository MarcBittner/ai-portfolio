# agentic-dev-adoption-planner

A workbench for the engineer who takes a customer from signed contract to governed, working agentic development. Feed it a customer's discovery notes and team structure; it recommends an architecture, writes the Terraform, checks that Terraform against recorded agent sessions, lays out an onboarding plan with owners and sourced risks, watches eight weeks of adoption numbers, and turns what repeats across customers into reusable patterns.

**Live:** https://agentic-dev-adoption-planner.demo.tanglement.ai. Three fictional customers; nothing here is real data.

## Try this (about 3 minutes)

1. Press **1. Larch Bank: a clean rollout**. A regulated bank with no internet from workspaces gets a *centralized harness*, with the reasons quoted from the notes and a four-row comparison (credentials, egress, logging, policy) of workspace-local tooling against a central gateway. The Terraform is marked READY only after every check passed, including a replay of 20 recorded agent sessions.
2. Press **2. Tern Logistics: the pilot is failing**. The Terraform is BLOCKED: 14 of 24 recorded sessions would not run. Diagnose names the cause (workspaces do not trust the inspecting proxy's CA), quotes the log lines, links the discovery note that predicted it, and notes that developers worked around it with personal keys.
3. Press **3. Quill Games: adoption stalled**. Eight weeks of numbers show approval wait rising from 3 to 44 hours while usage flattens; the call is "approval bottleneck", with the weeks as evidence and a fix.
4. Press **4. Patterns across customers**. Facts seen with two or more customers (inspecting proxies, split DNS, approval gates, no audit trail) become checklists.
5. Press **5. Show the eval**: per-fact numbers, the sentences it gets wrong, the gate.
6. Paste your own log lines into step 3. Unknown failures get "inconclusive", not a guess.

Tick the optional box to let a free hosted model word the recommendation and the diagnosis. The page says which model answered, and says so when its wording was rejected.

## Why it is built this way

- **The code decides; the model words it.** Architecture, risk, cause and "ready" come from tested rules. Model wording is kept only if it names the same architecture or cause the rules found.
- **Nothing is ready without a validator pass.** The validator reads the rendered Terraform text, so a hand edit that opens egress or puts a key in an environment variable is caught.
- **Every item has a source:** a note id and the sentence it came from, a log line number, or a recorded session.
- **Works offline.** No key is needed.

## Run locally

```bash
cd projects/agentic-dev-adoption-planner
./run.sh setup
./run.sh serve     # http://127.0.0.1:8023
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; static page, no build step. In-memory data, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB.
- `extract.py`: sentence-level facts (cloud, air-gap, TLS inspection, keys in environments, missing audit trail, compliance regimes, identity provider, Terraform, approval gates, split DNS, DR, overlay network, FinOps). Each fact keeps its note id and sentence.
- `arch.py`: centralized harness when any of air-gap, keys in environments, no audit trail or compliance regime is present; otherwise a workspace-local pilot that centralizes before a second team joins. Also rollout waves from team structure, onboarding tasks with owner and week, risks, and product feedback.
- `artifact.py`: renders a Terraform module call for AWS (EKS, Secrets Manager, IRSA, object-lock audit bucket) or Azure (AKS, Key Vault, workload identity, immutable log workspace). `validate` parses the text and runs: gateway-only egress, no wildcard destination, secret-manager credentials, audit sink, human approval on merge, plus conditional checks (inspection CA, group sync, private DNS zone, second region), then replays the recorded sessions (destination allowed, credential not from the environment, TLS verified, audit record present).
- `diagnose.py`: regex signatures in a fixed priority (untrusted inspection CA, gateway DNS, identity denied, OOM, approval queue); a direct provider call with an environment key is reported as a workaround, not a cause.
- `adoption.py`: gateway share collapse, approval wait at least doubled and above 18 hours, or usage falling from its peak. `patterns.py`: facts seen with at least two customers.
- `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`); fallback tiers are labelled.
- `evaluate.py`: 24 labelled sentences, 12 labelled logs, 9 validator cases (three customers plus six mutated Terraform files that must stay blocked), 7 adoption series, pattern and grounding checks. Gate: extraction F1 at least 0.9, diagnosis at least 0.9, no mutated file marked ready, nothing ungrounded. Cases are written alongside the rules, so this is a regression guard, not a benchmark; known misses (a paraphrased "we cannot tell what the bots did") are kept in the set.
- Limits: rules, not semantic understanding; the model pass only rewords.
