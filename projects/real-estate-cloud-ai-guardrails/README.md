# real-estate-cloud-ai-guardrails

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Secure-by-design guardrails for a real-estate cloud and AI platform, written as code: an AWS estate that holds resident and tenant records across a property portfolio and runs a Bedrock-hosted AI assistant. Seven rules check Terraform-style resources: open admin ports, a database that is public, a role that can read across properties, wildcard IAM, an unprotected resident bucket, an AI feature that sends resident data to a model without controls, and an audit trail that misses resident-data reads. A dashboard shows the findings by severity, control family, owner and due date. A drift report compares what the code declares with what is deployed. An agent turns each finding into a fix pull request: it builds the options, re-runs the rules on the patched state, measures the blast radius and recommends one. Nothing is applied without a named approver, and a change that is too large or cannot be undone is blocked. A second tab brings up a new environment as a pipeline run and shows a bad change being caught before and after apply. A language model writes the short notes; it never decides anything.

**Live:** https://real-estate-cloud-ai-guardrails.demo.tanglement.ai. Everything is synthetic and every apply is simulated.

## Why this fits a Staff Security Engineer, Cloud & AI Platform

The role turns security requirements into reusable modules, automated checks and secure defaults rather than documents and findings lists. This demo does that end to end on a synthetic real-estate estate:
- Terraform-style controls with safe rollout: policy tests gate the plan, a canary cell is verified after apply and rolled back on failure.
- Least-privilege IAM and property (tenant) isolation: wildcard roles and bucket-wide reads across properties are found with the evidence that triggered them.
- Data protection: KMS customer keys, TLS-only policies, public access blocks and backups on resident-data buckets and databases.
- Logging and evidence: CloudTrail log validation and data events, plus a hash-chained approval log that GRC can read without manual reporting.
- AI platform controls: a Bedrock-hosted assistant on resident data must have PII redaction, an output guardrail against leaks and injected instructions, and a per-property retrieval filter.
- Severity and ownership standards: every finding has an owner and a due date (7, 30, 90 days), and a fix ships as a pull request that is re-tested before a named person approves it.

## Try it in three minutes

1. The page opens on **prod-us**: 20 resources built by an older module plus some hand edits. Press **Analyze**. The dashboard shows seven findings (3 critical, 3 high, 1 medium) with a due date per severity, who owns each one, and which control families are failing. Three are hand edits (drift) and four are module defects. The drift report lists five changes; two are harmless and are not flagged.
2. Open the open-SSH finding. The agent tests three options. Removing the hand-made rule is recommended. Removing every admin rule clears the finding too, but it would cut on-call access to every cell (2,000 properties), so the gate blocks it. Press **Show diff** for the Terraform change.
3. Press **Approve** on the blocked option: refused. Press **Approve** on the recommended one with the name box empty: refused. Type a name and approve: the change is applied in simulation, the finding disappears and a hash-chained audit entry appears.
4. Open the AI assistant finding: it reads resident records for 800 properties with no PII redaction, no output guardrail and no per-property retrieval filter. Open the property-isolation finding: a role reads the shared bucket without a per-property prefix. Open the IAM finding to see an option that looks plausible (attach a permissions boundary) but does not clear it, which the re-test shows.
5. Open **Bring up an environment**. The clean run creates the whole environment. The second run (a refactor that opens the admin group to the world) is stopped by the policy tests with nothing created. The third (a provider default that makes the resident database public, visible only after apply) is caught on the first cell and rolled back, so the blast radius is 40 properties of 100.
6. Open **Policy tests** and **Eval**. **Explain with model** on any result sends the computed facts to the shared free LLM gateway; the page says which tier answered, and a reply that adds a number or claims an apply is replaced by the template.

## Why it is built this way

- Code decides, the model narrates. Rules, drift, options, blast radius and ranking are plain tested functions. The model rewords a summary and its reply is accepted only if every number in it is in the facts.
- A fix is only a candidate until it is tested. Each option is applied to a copy of the state and the rules are run again: it must clear the finding and add none. That is the same check a pipeline would run on the pull request.
- Drift and module defects are different fixes. A hand edit is reverted to the declared state; a module defect is fixed in the module so the next environment is born right. The page says which one a finding is, and that is how a one-off becomes a systemic fix.
- AI features are part of the baseline, not an exception. The assistant is checked for the same things as a database: what data reaches it, what it may retrieve, and what comes back.
- Approval is part of the data flow. There is no apply path without a named approver, a blocked option cannot be approved even if the request is forged, and each decision is chained by hash into an audit log.
- An environment is a pipeline run. The same rules that review a running estate gate the plan of a new one, and a post-apply verify with rollback covers what static checks cannot see.
- The demo runs without any model. The tests and the eval never call one.

## Run it

```bash
cd projects/real-estate-cloud-ai-guardrails
pip install -e ".[dev]"
uvicorn secbase.api:app --port 8060         # open http://127.0.0.1:8060
pytest -q
python -m secbase.evaluate                  # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes.

## Technical details

- **State** (`site.py`). A resource is a dict with a type and name, rendered as HCL (`hcl.py`). `build(env, module_version, cells)` is the module: 2.1.0 builds prod-us with provider encryption on the property-exports bucket, bucket-wide reads for the property role, an unguarded assistant and a trail without data events; 2.4.0 fixes all four; 2.5.0 and 2.4.1 are the two bad versions used by the pipeline. `drifted` adds five out-of-band edits. prod-us has 20 deployed resources and 19 declared.
- **Rules** (`rules.py`). Seven functions over a state, each with a control family, a severity and a due date (7, 30, 90 days). Admin group reachable from outside the VPN range, or any non-approved group open to the world; resident database public, unencrypted or with under seven days of backups; property role with bucket-wide reads on a shared bucket; wildcard action on every resource (the MFA-gated break-glass role is exempt); resident bucket missing a customer key, versioning, public access block, TLS-only policy or access logging; assistant on resident data missing redaction, output guardrail or per-property retrieval filter; trail missing log validation or data events for a resident bucket. Each finding carries the evidence numbers.
- **Decoys** (`policytests.py`). Six states that must stay silent: the public load balancer on 443, the break-glass role, a log bucket without a key, a public-assets bucket, a synthetic sandbox database, a help-center bot with no resident data. 20 cases in all, including the unmodified module output with zero findings.
- **Options and gate** (`remediate.py`). Each option is a list of set, add and delete operations. `assess` applies them to a copy, re-runs every rule (cleared, newly introduced), re-diffs against the declared state (does it leave drift), renders the unified diff of the HCL and computes the plan line. The gate allows at most 50 properties disrupted, one service touched and a reversible change. Ranking is gate pass, then cleared, then fewest new findings, then no leftover drift, then a fixed preference. The first option is recommended only if it passes all four.
- **Agent steps** (`service.py`). Inspect, compare with declared, simulate each option, choose. They are a record of what the code did, shown in the page; the model is not choosing. The dashboard numbers (severity, family coverage, owner) come from the same findings list.
- **Pipeline** (`pipeline.py`). Stages: validate references, policy tests on the planned state plus the fixture suite, plan counts, canary apply of the shared resources and the first cell, verify with the rules on what is deployed, apply the rest. A failed verify restores the previous state version. staging-b is two cells of 40 and 60 properties.
- **Actions** (`actions.py`). A named approver of two or more characters, one decision per finding, blocked options refused, and a hash that covers the previous hash. State is per browser session, in memory, capped; applied changes replay onto the seeded state.
- **Model path** (`llm.py`). One call per note (60 tokens, which the gateway sends to its small CPU lane) to `{LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id forwarded. On a gateway error, an offline tier, or a reply that adds a number or claims an apply, the template is shown and the label says so. The free gateway tier is a small CPU model, so replies are short and sometimes loose; the numbers are checked, the wording is not.
- **Eval** (`evaluate.py`, report in `eval-report.md`). Seven seeded problems and six decoys with a stored key: detection precision and recall, origin (hand edit or module), recommended option, set of blocked options, recommended fix clears and adds nothing, approval refusals, three pipeline outcomes, the policy fixtures, and zero findings after applying every recommended fix. The data is synthetic and written alongside the rules, so the scores show the harness and the regression gate working, not accuracy on real infrastructure; the tests break an answer key on purpose to show the gate fails.
- **Limits.** Python and HCL text, not a Terraform provider: a production version would run the same rules as OPA or Conftest over `terraform show -json` and read live state from AWS Config. No cloud account is touched.
