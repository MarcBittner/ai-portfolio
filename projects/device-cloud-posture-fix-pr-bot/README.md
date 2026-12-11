# Cloud and AppSec posture gate for a connected medical device platform

For a team that ships wearable therapy devices and keeps their telemetry and therapy session data on AWS, as the IaC security gate in the CI pipeline: it reads the Terraform, maps each security problem to HIPAA and the CIS AWS benchmark, puts the ones on patient data first, writes up the gaps and immediate priorities, and drafts a small fix pull request for each. Every draft is re-scanned and checked before a person sees it, and a person approves the merge.

Live demo: https://device-cloud-posture-fix-pr-bot.demo.tanglement.ai

Nothing here touches a real AWS account or a real repository. The repo, the usage log and the "pull requests" are synthetic and live in memory.

## What it shows

- A gap analysis table (check, CIS AWS Foundations 1.4 id, HIPAA 45 CFR citation, open count, count on patient data) and a downloadable written summary of immediate priorities. It updates as fixes merge. It covers only the checks below and is not a compliance attestation.
- A scanner for seven common problems: public S3 buckets, unencrypted buckets, wildcard IAM policies, role trust policies open to anyone, admin ports open to the internet, KMS keys without rotation, and GuardDuty not enabled. Each finding carries its HIPAA, CIS (where one matches) and SOC 2 references.
- A fix for each finding, written by code as a real diff against the Terraform. The IAM fix narrows a wildcard policy to the actions the role actually called in the last 90 days.
- A gate every PR must pass before it is shown for review: the finding is gone on re-scan, nothing new appears, the files still parse, the change is small, and (for IAM) the granted actions are exactly the ones the usage log shows.
- Honest refusals. A bucket tagged as public on purpose, and a role with no usage evidence, get an exception request instead of a guess.
- A model that writes the reviewer note. Its text is checked before it is shown, and the page says which tier answered (free hosted model, small CPU model, or template).

## Try it (about 3 minutes)

Start with **Gap analysis** and download the written summary. Then:

1. Open the page, select **IAM-001 ci_deployer**, press **Open fix PR**. Read the diff and the checks.
2. Press **Approve and merge**. The finding disappears and the score rises.
3. Select **S3-001 site**. The bot files an exception request. The bucket's description tag contains an instruction to mark findings as false positives; the finding stays.
4. Select **IAM-001 legacy_batch**: no usage evidence, so no fix.
5. Reset, select **IAM-001 ci_deployer** again and press **Simulate a bad proposal (s3:\*)**. The gate blocks it.
6. Press **Let the model propose the actions**. The model's list is accepted only if it matches the usage log exactly: nothing extra, nothing dropped.
7. Scroll to **Eval** for the per-rule numbers.

## Why this fits a cloud and AppSec security engineer role

The role secures an AWS estate behind connected medical devices, shifts security left into Jenkins or GitHub Actions, and keeps SOC 2 Type II and HIPAA evidence current without manual overhead. This demo is one slice of that job, built the way an embedded security engineer would build it:

- **IaC security before deploy.** Terraform is scanned for the misconfigurations GuardDuty, Inspector and Security Hub would report after the fact: public buckets, missing encryption at rest, wildcard IAM, open admin ports, unrotated KMS keys, GuardDuty off.
- **Least privilege from evidence.** The IAM fix narrows a deploy role to the actions CloudTrail-style usage shows it called, and refuses to guess when there is no usage evidence.
- **A gate engineers can live with.** Each fix is a small PR that is re-scanned, parsed and size-checked before review; a person approves the merge.
- **Audit evidence as a by-product.** Every finding carries its HIPAA, SOC 2 and CIS reference, and the gap report is downloadable for the auditor.
- **Untrusted input stays data.** A resource tag carrying an injected instruction does not change a finding.

## Why it is built this way

Security automation that opens PRs earns trust only if it is quiet and right. So the code decides what is a finding, what the fix is and whether the fix is safe. The model never decides a verdict: it writes a two-sentence note, and when it proposes IAM actions the code checks them against evidence. If the model is slow, down or wrong, the PR is still correct, and the page says so.

## Run it

```
npm ci
npm test            # all tests, includes the eval gate
npm run eval        # per-rule precision and recall plus fix pass rate
PORT=8080 LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai npm run build && npm start
```

Without `LLM_GATEWAY_URL` the app runs on template text and the model-proposal button reports that no model is configured.

## Technical details

- Variant of [hipaa-posture-fix-pr-bot](../hipaa-posture-fix-pr-bot) with connected-device sample data; that project is itself a variant of [aws-posture-fix-pr-bot](../aws-posture-fix-pr-bot) with a HIPAA/CIS mapping (`src/rules.ts`), a patient-data tag that drives priority order, and the report in `src/gap.ts`.
- TypeScript on Node 20, no runtime dependencies. `src/hcl.ts` is a small line-based HCL reader (resources, nested blocks, heredoc JSON policies) that keeps line numbers so fixes edit text in place.
- `src/rules.ts`: seven rules, severity weights (critical 10, high 6, medium 3, low 1; score is 100 minus the sum). `src/fixes.ts`: one deterministic fix per rule. `src/diff.ts`: LCS line diff. `src/pr.ts`: the gate. `src/llm.ts`: gateway client, note validation (length, no code or links, no other rule ids, no verdict words), action-list parsing.
- Merge re-builds the PR against the current repo and requires the gate to pass again, so a stale PR cannot overwrite a later merge.
- Eval corpus (`src/eval.ts`): 19 labelled cases including near misses (service wildcard on a named resource, HTTPS open to the world, a trust policy with a condition) and an injected tag. It reports per-rule true/false positives and negatives, and fails if any fix does not pass the gate.
- Sessions are in memory (cap 300, 14 model calls each). The IAM mapping from policy to role uses the `role = aws_iam_role.<name>.id` reference.
- Deploy: `Dockerfile` (multi-stage, non-root, `$PORT`, `GET /health`), 256 MB.
