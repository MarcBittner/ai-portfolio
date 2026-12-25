# Cloud change review with evidence

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terraform-pr-evidence-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Rust](https://img.shields.io/badge/Rust-2021-000000?logo=rust&logoColor=white)](https://www.rust-lang.org/)
[![axum](https://img.shields.io/badge/axum-0.7-333333)](https://github.com/tokio-rs/axum)

An engineer changes a few lines of cloud settings and asks for review. The change looks small,
but it may let a public service read customer data. This app follows the change through the
permissions each service has and shows the evidence for each finding.

**Live demo: [terraform-pr-evidence-review.demo.tanglement.ai](https://terraform-pr-evidence-review.demo.tanglement.ai)**

The accounts, services and data are invented.

![A blocked pull request with its chain of evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-pr-evidence-review/docs/main.webp)

## Try it

1. The page opens on **PR #482: let the log shipper read export files**. The verdict is Block, because the role is shared and a public service gains access too.
2. Under **Findings and evidence**, press **E6** to read the raw record, then **Close**.
3. Press **Write the comment with the model**. A short comment appears. This can take a minute.
4. Press **PR #490: give the report job a queue**. Part of the account could not be read, so the verdict is Cannot verify. **PR #486: let the invoice worker send to its queue** reads Pass.
5. Press **Eval**. A reviewer that reads only the change scores 9 of 24 on the prepared cases.

## Screens

| Screen | What it does |
|---|---|
| Review a pull request | Verdict, the change, what each service can now reach, findings, comment and merge gate |
| Eval | Scores this reviewer and a simpler one on prepared cases |

## How the AI is kept honest

- **Code sets the verdict and the model writes the comment.** A model's comment is dropped if it uses a listed approval phrase on a change that did not pass, or cites an unknown label written as a capital E and digits. The limit: other wrong statements can get through.
- **Some gaps in the account read stop a pass.** For a role those functions or tasks use, a refused call reported as text, a list marked `truncated` or a role policy known only after apply gives Cannot verify, or Block if something critical was found. The limit: other gaps, such as a missing account read or another error shape, can still pass.
- **A blocked or unverified change is not open to approval.** The server turns down the approve request. The limit: there is no sign-in.
- **Some instructions written into a change are flagged.** The text is scanned for a few phrasings, and the flag does not set the verdict. The limit: line breaks and other wording slip past, and the `data_class` and `exposure` tags do change the verdict.

![The score table comparing the two reviewers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-pr-evidence-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Plan JSON and account read] --> G[graph.rs]
  G --> I[iam.rs]
  I --> R[review.rs: verdict]
  R --> L[audit.rs: chained log]
  R --> N[narrate.rs: check comment]
  N -.optional.-> M[Model gateway]
  R --> W[Web page]
  N --> W
```

## Stack

| Layer | Choice |
|---|---|
| Language | Rust, 2021 edition |
| Web | axum on tokio |
| Page | One static file with its own script |
| Data | A JSON account read, reviews held in memory |
| Tests | Rust tests run by cargo |
| Packaging | Dockerfile |

## Run it

You need a current Rust toolchain. From this folder:

```sh
cargo test --release
PORT=8080 cargo run --release
```

Then open http://127.0.0.1:8080.

## Technical details

- **Inputs.** The demo reads a plan and a JSON picture of the account. It does not call a cloud provider.
- **Rules.** In a policy that can be read, an explicit Deny without a condition beats an Allow. A `NotAction` or `NotResource` statement makes its whole policy unreadable.
- **The model.** `LLM_GATEWAY_URL` turns the model comment on. Without it, rules write the comment.
- **Privacy.** No database and no sign-in. Recent reviews are held in memory. With a model turned on, the comment button sends details of the review to the gateway.
- **Limits.** One provider (AWS), a fixed set of actions, and no permission boundaries, organisation policies or resource policies.
- **Eval.** The cases were written with the rules, so they catch regressions and do not measure accuracy on new code.
- **Tests.** They cover verdicts, the evidence chain, unreadable input, Deny rules, comment checks and the API.
