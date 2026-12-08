# student-data-aws-guardrails

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Security guardrails for an AWS estate that holds student records, written as code. Seven rules check Terraform-style resources: open admin ports, a database that is public, a role that can read across districts, wildcard IAM, an unprotected student bucket, an AI feature that sends student data to a model without controls, and an audit trail that misses student-data reads. A dashboard shows the findings by severity, control family, owner and due date. A drift report compares what the code declares with what is deployed. An agent turns each finding into a fix pull request: it builds the options, re-runs the rules on the patched state, measures the blast radius and recommends one. Nothing is applied without a named approver, and a change that is too large or cannot be undone is blocked. A second tab brings up a new environment as a pipeline run and shows a bad change being caught before and after apply. A language model writes the short notes; it never decides anything.

**Live:** https://student-data-aws-guardrails.demo.tanglement.ai. Everything is synthetic and every apply is simulated.

## Try it in three minutes

1. The page opens on **prod-us**: 20 resources built by an older module plus some hand edits. Press **Analyze**. The dashboard shows seven findings (3 critical, 3 high, 1 medium) with a due date per severity, who owns each one, and which control families are failing. Three are hand edits (drift) and four are module defects. The drift report lists five changes; two are harmless and are not flagged.
2. Open the open-SSH finding. The agent tests three options. Removing the hand-made rule is recommended. Removing every admin rule clears the finding too, but it would cut on-call access to every cell (2,000 districts), so the gate blocks it. Press **Show diff** for the Terraform change.
3. Press **Approve** on the blocked option: refused. Press **Approve** on the recommended one with the name box empty: refused. Type a name and approve: the change is applied in simulation, the finding disappears and a hash-chained audit entry appears.
4. Open the AI assistant finding: it reads student records for 800 districts with no PII redaction, no output guardrail and no per-district retrieval filter. Open the district-isolation finding: a role reads the shared bucket without a per-district prefix. Open the IAM finding to see an option that looks plausible (attach a permissions boundary) but does not clear it, which the re-test shows.
5. Open **Bring up an environment**. The clean run creates the whole environment. The second run (a refactor that opens the admin group to the world) is stopped by the policy tests with nothing created. The third (a provider default that makes the student database public, visible only after apply) is caught on the first cell and rolled back, so the blast radius is 40 districts of 100.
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
cd projects/student-data-aws-guardrails
pip install -e ".[dev]"
uvicorn secbase.api:app --port 8060         # open http://127.0.0.1:8060
pytest -q
python -m secbase.evaluate                  # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes.

## Technical details

- **State** (`site.py`). A resource is a dict with a type and name, rendered as HCL (`hcl.py`). `build(env, module_version, cells)` is the module: 2.1.0 builds prod-us with provider encryption on the district-exports bucket, bucket-wide reads for the district role, an unguarded assistant and a trail without data events; 2.4.0 fixes all four; 2.5.0 and 2.4.1 are the two bad versions used by the pipeline. `drifted` adds five out-of-band edits. prod-us has 20 deployed resources and 19 declared.
- **Rules** (`rules.py`). Seven functions over a state, each with a control family, a severity and a due date (7, 30, 90 days). Admin group reachable from outside the VPN range, or any non-approved group open to the world; student database public, unencrypted or with under seven days of backups; district role with bucket-wide reads on a shared bucket; wildcard action on every resource (the MFA-gated break-glass role is exempt); student bucket missing a customer key, versioning, public access block, TLS-only policy or access logging; assistant on student data missing redaction, output guardrail or per-district retrieval filter; trail missing log validation or data events for a student bucket. Each finding carries the evidence numbers.
- **Decoys** (`policytests.py`). Six states that must stay silent: the public load balancer on 443, the break-glass role, a log bucket without a key, a public-assets bucket, a synthetic sandbox database, a help-center bot with no student data. 20 cases in all, including the unmodified module output with zero findings.
- **Options and gate** (`remediate.py`). Each option is a list of set, add and delete operations. `assess` applies them to a copy, re-runs every rule (cleared, newly introduced), re-diffs against the declared state (does it leave drift), renders the unified diff of the HCL and computes the plan line. The gate allows at most 50 districts disrupted, one service touched and a reversible change. Ranking is gate pass, then cleared, then fewest new findings, then no leftover drift, then a fixed preference. The first option is recommended only if it passes all four.
- **Agent steps** (`service.py`). Inspect, compare with declared, simulate each option, choose. They are a record of what the code did, shown in the page; the model is not choosing. The dashboard numbers (severity, family coverage, owner) come from the same findings list.
- **Pipeline** (`pipeline.py`). Stages: validate references, policy tests on the planned state plus the fixture suite, plan counts, canary apply of the shared resources and the first cell, verify with the rules on what is deployed, apply the rest. A failed verify restores the previous state version. staging-b is two cells of 40 and 60 districts.
- **Actions** (`actions.py`). A named approver of two or more characters, one decision per finding, blocked options refused, and a hash that covers the previous hash. State is per browser session, in memory, capped; applied changes replay onto the seeded state.
- **Model path** (`llm.py`). One call per note (60 tokens, which the gateway sends to its small CPU lane) to `{LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id forwarded. On a gateway error, an offline tier, or a reply that adds a number or claims an apply, the template is shown and the label says so. The free gateway tier is a small CPU model, so replies are short and sometimes loose; the numbers are checked, the wording is not.
- **Eval** (`evaluate.py`, report in `eval-report.md`). Seven seeded problems and six decoys with a stored key: detection precision and recall, origin (hand edit or module), recommended option, set of blocked options, recommended fix clears and adds nothing, approval refusals, three pipeline outcomes, the policy fixtures, and zero findings after applying every recommended fix. The data is synthetic and written alongside the rules, so the scores show the harness and the regression gate working, not accuracy on real infrastructure; the tests break an answer key on purpose to show the gate fails.
- **Limits.** Python and HCL text, not a Terraform provider: a production version would run the same rules as OPA or Conftest over `terraform show -json` and read live state from AWS Config. No cloud account is touched.
