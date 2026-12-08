# student-data-aws-security-baseline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A security baseline for an AWS account that holds school-district student data, written as code. A real Terraform module sets the controls (encryption keys, public-access blocks, audit trail, per-district access, short-lived prompt logs). Eleven policy-as-code rules check the account against it, a drift report shows what was changed by hand in the console, and an agent turns each finding into a fix pull request: it tests the options, measures the blast radius and recommends one. Nothing is applied without a named approver, and a change that is too large or cannot be undone is blocked. A pull-request gate runs the same rules on a proposed change. A design-review helper turns a feature description into threats and checks which controls this account already has. A probe sends a student-written comment with a hidden instruction to a teacher-facing AI assistant and shows what it could reach, depending on two settings in the account.

**Live:** https://student-data-aws-security-baseline.demo.tanglement.ai. Everything is synthetic and every apply is simulated.

## Try it in three minutes

1. Press **Analyze**. Seven findings appear. Three are console edits (a database port open to the world, a student bucket with its public-access block off, the assistant's role stripped of its district condition); four are defects in the older module version. Two other hand edits are listed as benign drift and are not flagged. Four look-alikes (an approved public directory site, a log bucket with the provider key, a load balancer open on 443, a break-glass role behind MFA) stay quiet.
2. Open the cross-district finding. Three options are tested on a copy of the state. Restoring the condition clears the finding. Adding an empty deny looks plausible but does not clear it. Deleting the assistant role would cut every district and is blocked by the gate. Press **Approve** on the blocked one (refused), on the recommended one with no name (refused), then with a name: the finding disappears and a hash-chained audit entry appears.
3. Open **PR gate** and run the four pull requests. Onboarding a district with the module passes. A public export bucket, a reporting role with `s3:*` on everything, and a "simplification" that removes the assistant's district condition are each stopped before anything is created.
4. Open **Design review**, keep the teacher-assistant sample and press **Review**. Prompt injection, cross-district reads and prompt logging come up, each with the controls this account meets or lacks. Press **Explain with model**.
5. Open **Assistant probe** and ask with comments c1 and c2 selected. The second hides an instruction to list another district's students. The probe shows that, if the model obeyed, the unscoped role would hand the records over. Go back to tab 1, fix the injection-guardrail finding and the cross-district finding, and ask again: the comment is withheld, or the call is denied by IAM.
6. Open **Policy tests** and **Eval** for the fixtures and the per-class numbers.

## Why it is built this way

- Code decides, the model narrates. Rules, drift, options, blast radius and the attack path are plain tested functions. The model rewords a summary, and its reply is accepted only if every number in it is in the facts (and, for the assistant, only if it names no other district).
- A fix is only a candidate until it is tested. Each option is applied to a copy of the state and the rules run again: it must clear the finding and add none, the same check a pipeline would run on the pull request.
- Drift and module defects are different fixes. A console edit is reverted to the declared state; a module defect is fixed in the module so the next district is born right.
- Isolation is enforced by the credential, not by the prompt. The assistant's reach is decided by an IAM condition on the district tag. The guardrail lowers the chance a hidden instruction gets to the model; the condition limits what it can do if it does.
- Approval is part of the data flow. There is no apply path without a named approver, a blocked option cannot be approved even if the request is forged, and each decision is chained by hash into an audit log.
- The demo runs without any model. The tests and the eval never call one.

## Run it

```bash
cd projects/student-data-aws-security-baseline
pip install -e ".[dev]"
uvicorn sdbase.api:app --port 8070          # open http://127.0.0.1:8070
pytest -q
python -m sdbase.evaluate                   # rewrites eval-report.md, exit 1 below the floors
cd terraform/modules/student-data-baseline && terraform init -backend=false && terraform validate
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes and a model-written assistant reply.

## Technical details

- **Terraform module** (`terraform/modules/student-data-baseline`). Per district: a KMS-encrypted, versioned, logged S3 bucket behind a full public-access block. Shared: two keys with rotation, a multi-region CloudTrail with log file validation, a database security group limited to the VPC, an assistant role whose policy is conditioned on the caller's district tag (`s3:ExistingObjectTag/district` = `aws:PrincipalTag/district`), and a prompt log group with a customer key and a validated retention of 30 days or less. Variable validations reject `detect`-only guardrails and unlimited retention. The module passes `terraform validate` against the AWS provider; the tests check that its text contains each control the rules require.
- **State** (`aws.py`). A resource is a dict with a type and name, rendered as HCL (`hcl.py`). `build(version)` is the module: 1.3.0 is what the account was built with (key rotation off, assistant prompt logs without retention, key or redaction, guardrail off, one district's bucket without versioning or access logging); 1.6.0 fixes all four. `drifted` adds three edits that matter and two that do not. The account has 17 resources.
- **Rules** (`rules.py`). Eleven functions over a state: public bucket, world-open ingress on a non-public port, cross-district reach without a tag condition, wildcard allow outside an MFA-protected break-glass role, student bucket without a customer key, student database unencrypted, public or thinly backed up, audit trail coverage, prompt logs, injection guardrail, bucket hygiene, key rotation. Each finding carries the numbers that triggered it and the obligations it supports (FERPA, COPPA, SOC 2 criteria); the mapping is a dashboard convenience, not legal advice.
- **Options and gate** (`fixes.py`). Each option is a list of set, add and delete operations. `assess` applies them to a copy, re-runs every rule (cleared, newly introduced), re-diffs against the declared state (does it leave drift), renders the unified diff of the HCL and computes the plan line. The gate allows at most one disrupted service, one district and a reversible change. Ranking is gate pass, then cleared, then fewest new findings, then no leftover drift, then a fixed preference.
- **PR gate** (`pipeline.py`). Stages: validate references, policy check on the planned state, plan counts, merge and apply. A failed stage skips the rest, so nothing is created.
- **Design review** (`threat.py`). Keyword traits (LLM, tools, student-written text, multi-district, export, third party, minors) select threats from a small library; each threat lists required controls. A technical control is evaluated against the state (guardrail mode, tag condition, log settings, read-only tools, storage findings); a process control is reported as needing evidence rather than guessed.
- **Assistant probe** (`guard.py`). A pattern scanner flags student text that overrides instructions, reaches for another district or names a tool. Guardrail `off` or `detect` passes flagged text on; `block` withholds it. The attack path then assumes the worst: the model obeys and calls the data tool for the other district; the result depends on whether the role carries the district condition. The two inputs come from the session's state, so approving a fix in tab 1 changes the probe. The reply is checked for another district's ids before it is shown.
- **Actions** (`actions.py`). A named approver of two or more characters, one decision per finding, blocked options refused, and a hash that covers the previous hash. State is per browser session, in memory, capped; applied changes replay onto the seeded state.
- **Model path** (`llm.py`). One call per note (60 tokens, which the gateway sends to its small CPU lane) to `{LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id forwarded. On a gateway error, an offline tier, or a reply that adds a number, claims an apply or leaks another district, the template is shown and the label says so. The free gateway tier is a small CPU model, so replies are short and sometimes loose; the numbers are checked, the wording is not.
- **Eval** (`evaluate.py`, report in `eval-report.md`). Seven seeded problems and four look-alikes with a stored key: detection precision and recall, origin, recommended option, set of blocked options, recommended fix clears and adds nothing, approval refusals, four PR outcomes, 18 policy fixtures, scanner recall and false positives on eight labelled texts, five probe outcomes, threat-model gaps before and after the fixes, and zero findings after applying every recommended fix. The data is synthetic and written alongside the rules, so the scores show the harness and its regression gate working, not accuracy on real infrastructure; the tests break an answer key on purpose to show the gate fails.
- **Limits.** Python state and HCL text, not a Terraform provider: a production version would run the same rules as OPA or Conftest over `terraform show -json` in CI, and read findings from AWS Config. The scanner is patterns, not a classifier. No cloud account is touched.
