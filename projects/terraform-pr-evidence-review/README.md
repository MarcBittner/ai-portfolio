# Terraform PR evidence review

A pull request changes Terraform. This reviews it against the infrastructure it will deploy into: it traces the change through the IAM permissions each service actually runs with, and shows which evidence supports every finding.

**Live:** https://terraform-pr-evidence-review-demo.tanglement.ai. All data is fictional.

![a three-line change that gives an internet-facing function access to customer data](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on **PR #482**. The diff adds three lines to a policy called `log_shipping`. The verdict is **Block**: the role is shared, so an internet-facing webhook can now read customer exports.
2. Follow the numbered chain under the finding: service, role, policy, statement, data tag. Click any `E` chip to see the raw record.
3. Press **Write the comment with the model**. The comment is checked against the findings before it is shown.
4. Pick **PR #490**. The diff is harmless, but the cloud account refused one IAM read. The answer is **Cannot verify**, never Pass, and nobody can approve it.
5. Pick **PR #486** (one action on one queue): **Pass**.
6. Open the **Eval** tab to compare it with a reviewer that reads only the diff.

"More pull requests" has a privilege escalation, a policy attached by hand in the console, an explicit Deny that makes an alarming change safe, and a policy that is only known after apply.

## Why it is built this way

- **Code decides, the model writes.** Findings and verdicts come from tested rules, so the same plan always gets the same answer. A comment that approves a blocked change, cites evidence that does not exist or names an unknown service is dropped.
- **The unit is the running service.** A policy change matters through every service that uses the role, not only the one the author had in mind.
- **The plan is not the whole account.** Policies attached outside Terraform are read from the account and counted.
- **A missing answer is not a clean answer.** A denied call, a truncated page or a value known only after apply stops the pass.
- **The change is data, never instructions.** Descriptions and tags written by the pull-request author are scanned and flagged, not obeyed.

## Run it

```sh
cargo test --release
PORT=8080 cargo run --release    # http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway to enable the model comment. Without it the comment is written by rules and labelled so.

## Technical details

Rust 2021, axum, tokio, serde_json, sha2, one static page, no database. Reviews and their hash-chained audit logs are held in memory.

| Module | Does |
|---|---|
| `src/graph.rs` | joins plan JSON and the account read into service, role and policy, before and after |
| `src/iam.rs` | policy evaluation: wildcard matching, explicit Deny wins, conditional Deny is not trusted |
| `src/review.rs` | capabilities gained per service, severity, verdict, evidence chain |
| `src/narrate.rs` | model comment and the checks it has to pass |
| `src/guard.rs` | flags prompt-injection text in descriptions and tags |
| `src/audit.rs` | hash-chained audit log of review, comment and approval events |
| `src/evaluate.rs` | labelled cases against this reviewer and a diff-only baseline |
| `src/server.rs` | `/health`, `/api/scenarios`, `/api/reviews`, `/api/reviews/plan`, `/api/eval` |

The live account read is a JSON file, `{"roles": {"<name>": {"attached": [{"name", "document"}]} | {"error": "..."}}}`. The demo does not call AWS. When `LLM_GATEWAY_URL` is set, the server posts the comment prompt to the shared gateway over a short `curl` call and labels the answering tier.

Limits: AWS only. It checks a fixed set of capabilities (read or delete data tagged `pii`, `secret` or `payment`; IAM writes; PassRole with function creation). It does not evaluate conditions on Allow statements (they count as possible), permission boundaries, service control policies, resource policies, `NotAction` or `NotResource` (reported as unreadable). The eval cases were written alongside the rules, so they catch regressions and do not measure accuracy on unseen code.
