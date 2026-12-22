# terraform-pr-evidence-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://terraform-pr-evidence-review-demo.tanglement.ai

![a blocked pull request with its chain of evidence](docs/screenshot.png)

An engineer changes a few lines of cloud configuration and asks for review. The diff looks small, but it may give a public service access to customer data. This tool follows the change through the permissions each running service has, and shows the evidence for every finding. Accounts, services and data are invented.

## Try it
1. The page opens on **PR #482**, which adds three lines to a policy. The verdict is **Block**: the role is shared, so a public webhook can now read customer exports.
2. Under **Findings and evidence**, press an **E** chip such as **E6** to see the raw record, then **Close**.
3. Press **Write the comment with the model**. A short review comment appears, with the name of the model that wrote it.
4. Pick **PR #490**. The diff is harmless, but one permission could not be read, so the answer is **Cannot verify**, never a pass. Pick **PR #486**: **Pass**.
5. Open the **Eval** tab to compare it with a reviewer that reads only the diff.

## Why it is built this way
- Tested code decides the verdict and a model only writes the comment. A comment that contradicts the findings or cites evidence that does not exist is dropped.
- A policy change is judged through every service that uses the role, not only the one the author had in mind.
- A denied call, a cut-off page or a value known only after apply stops the pass.
- Text written by the pull request author is scanned and flagged, never obeyed.

## Technical details
- Rust 2021, axum, tokio, one static page, no database. Reviews and their hash-chained audit logs are held in memory.
- `graph.rs` joins the plan and the account read, `iam.rs` evaluates policy, `review.rs` sets the verdict, `narrate.rs` checks the model comment.
- The account is a JSON file. The demo does not call AWS. `LLM_GATEWAY_URL` enables the model comment; without it, rules write it.
- Limits: AWS only, a fixed set of capabilities, and no evaluation of permission boundaries, service control policies or resource policies. The eval cases were written with the rules, so they catch regressions and do not measure accuracy on new code.
- Tests: `cargo test` covers verdicts, the evidence chain, unreadable input, Deny rules, comment checks and the API.

```sh
docker build -t terraform-pr-evidence-review . && docker run -p 8080:8080 terraform-pr-evidence-review
```
