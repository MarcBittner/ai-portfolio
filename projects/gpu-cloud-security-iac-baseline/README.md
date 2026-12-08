# gpu-cloud-security-iac-baseline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A security baseline for a GPU campus, written as code. Rules check Terraform-style resources (bare-metal management networks, tenant networks, model-weights storage, a Windows patch fleet, alerting). A drift report compares what the code declares with what is deployed. An agent turns each finding into a fix pull request: it builds the options, re-runs the rules on the patched state, measures the blast radius and recommends one. Nothing is applied without a named approver, and a change that is too large or cannot be reversed is blocked. A second tab brings up a whole new campus as one pipeline run and shows a bad change being caught before and after apply. A language model writes the short notes; it never decides anything.

**Live:** https://gpu-cloud-security-iac-baseline.demo.tanglement.ai. Everything is synthetic and every apply is simulated.

## Try it in three minutes

1. The page opens on **campus-a**: 25 resources built by an older module plus some hand edits. Press **Analyze**. Five findings appear, two marked as hand edits (drift) and three as module defects, with the numbers that triggered them (for example 160 BMCs reachable, a critical patch 41 days old on a 380-host ring). The drift report below lists four changes; two are harmless and are not flagged.
2. Open the BMC finding. The agent tests three options. Removing the hand-made rule is recommended. Removing every rule to the BMC network clears the finding too, but it would cut operator access to 160 hosts, so the gate blocks it. Press **Show diff** for the Terraform change.
3. Press **Approve** on the blocked option: refused. Press **Approve** on the recommended one with the name box empty: refused. Type a name and approve: the change is applied in simulation, the finding disappears and a hash-chained audit entry appears.
4. Open the patch finding. Approving the whole ring at once is blocked (380 hosts); the staged waves of 20, 100 and 260 hosts pass. Open the tenant-route finding to see an option that looks plausible (add a deny rule) but does not clear the finding, which the re-test shows.
5. Open **Bring up a campus**. The clean run creates the whole campus. The second run (a refactor that widens the BMC rule) is stopped by the policy tests with nothing created. The third (a provider default that only appears after apply) is caught on the first pod and rolled back, so the blast radius is one pod.
6. Open **Policy tests** and **Eval**. **Explain with model** on any result sends the computed facts to the shared free LLM gateway; the page says which tier answered, and a reply that adds a number or claims an apply is replaced by the template.

## Why it is built this way

- Code decides, the model narrates. Rules, drift, options, blast radius and ranking are plain tested functions. The model rewords a summary and its reply is accepted only if every number in it is in the facts.
- A fix is only a candidate until it is tested. Each option is applied to a copy of the state and the rules are run again: it must clear the finding and add none. That is the same check a pipeline would run on the pull request.
- Drift and module defects are different fixes. A hand edit is reverted to the declared state; a module defect is fixed in the module so the next campus is born right. The page says which one a finding is.
- Approval is part of the data flow. There is no apply path without a named approver, a blocked option cannot be approved even if the request is forged, and each decision is chained by hash into an audit log.
- A campus is a pipeline run. The same rules that review a running campus gate the plan of a new one, and a post-apply verify with rollback covers what static checks cannot see.
- The demo runs without any model. The tests and the eval never call one.

## Run it

```bash
cd projects/gpu-cloud-security-iac-baseline
pip install -e ".[dev]"
uvicorn secbase.api:app --port 8060         # open http://127.0.0.1:8060
pytest -q
python -m secbase.evaluate                  # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes.

## Technical details

- **State** (`site.py`). A resource is a dict with a type and name, rendered as HCL (`hcl.py`). `build(site, module_version, tenants)` is the module: 1.2.0 builds campus-a with basic weights protection on the second tenant, manual patch approval and a three-alert rule pack; 1.4.0 fixes all three; 1.5.0 and 1.4.1 are the two bad versions used by the pipeline. `drifted` adds four out-of-band edits. campus-a has 25 deployed resources and 24 declared.
- **Rules** (`rules.py`). Seven functions over a state: BMC network reachable from anything outside the jump range, tenant route into another tenant (CIDR overlap), weights bucket controls (customer key, versioning, object lock, public access block, readers limited to the tenant), critical patch pending more than 14 days on a production ring and not yet scheduled, required Prometheus alerts missing, badge-controller firmware below 3.4.0 and reachable, and world-open ingress that is not an approved public service on 80 or 443. Each finding carries the evidence numbers.
- **Decoys** (`policytests.py`). Four states that must stay silent: the approved public status page, old badge firmware on an isolated segment, an old patch on the lab ring, a log bucket without a lock. 14 cases in all, including the unmodified module output with zero findings.
- **Options and gate** (`remediate.py`). Each option is a list of set, add and delete operations. `assess` applies them to a copy, re-runs every rule (cleared, newly introduced), re-diffs against the declared state (does it leave drift), renders the unified diff of the HCL and computes the plan line. The gate allows at most 50 hosts disrupted, one tenant and a reversible change. Ranking is gate pass, then cleared, then fewest new findings, then no leftover drift, then a fixed preference. The first option is recommended only if it passes all four.
- **Agent steps** (`service.py`). Inspect, compare with declared, simulate each option, choose. They are a record of what the code did, shown in the page; the model is not choosing.
- **Pipeline** (`pipeline.py`). Stages: validate references, policy tests on the planned state plus the fixture suite, plan counts, canary apply of the shared resources and pod 1, verify with the rules on what is deployed, apply the rest. A failed verify restores the previous state version. campus-b is two tenants of 48 nodes.
- **Actions** (`actions.py`). A named approver of two or more characters, one decision per finding, blocked options refused, and a hash that covers the previous hash. State is per browser session, in memory, capped; applied changes replay onto the seeded state.
- **Model path** (`llm.py`). One call per note (60 tokens, which the gateway sends to its small CPU lane) to `{LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id forwarded. On a gateway error, an offline tier, or a reply that adds a number or claims an apply, the template is shown and the label says so. The free gateway tier is a small CPU model, so replies are short and sometimes loose; the numbers are checked, the wording is not.
- **Eval** (`evaluate.py`, report in `eval-report.md`). Five seeded problems and four decoys with a stored key: detection precision and recall, origin (hand edit or module), recommended option, set of blocked options, recommended fix clears and adds nothing, approval refusals, three pipeline outcomes, the policy fixtures, and zero findings after applying every recommended fix. The data is synthetic and written alongside the rules, so the scores show the harness and the regression gate working, not accuracy on real infrastructure; the tests break an answer key on purpose to show the gate fails.
- **Limits.** Python and HCL text, not a Terraform provider: a production version would run the same rules as OPA or Conftest over `terraform show -json`, and the patch rule would read WSUS or Intune state. No cloud, cluster or host is touched.
