# AWS posture fix-PR bot

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aws-posture-fix-pr-bot.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-20-339933?logo=nodedotjs&logoColor=white)

Cloud security tools often hand a team a long list and leave the fixing to them. This demo
reads the Terraform code for a cloud account, finds common security problems and drafts small
fixes for a person to approve.

**Live demo: [aws-posture-fix-pr-bot.demo.tanglement.ai](https://aws-posture-fix-pr-bot.demo.tanglement.ai)**

The repository, usage log and "pull requests" are invented. No real account is touched.

![A drafted fix with its diff and checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-posture-fix-pr-bot/docs/main.webp)

## Try it

1. The score reads 40. Select the IAM-001 finding for `ci_deployer` and press **Open fix PR**. Read the diff and the checks.
2. Press **Approve and merge**. The finding disappears and the score rises to 46.
3. Select the S3-001 finding for the `site` bucket and press **Ask the bot**. You get an exception request, not a change. Do the same for IAM-001 on `legacy_batch`, which has no usage record.
4. Press **Reset repo**, select `ci_deployer` again and press `Simulate a bad proposal (s3:*)`. The gate fails it and no approve button appears.
5. Press **Let the model propose the actions**. If the list does not match the log, no approve button appears.

## What it does

| Part | What it does |
|---|---|
| Posture score | A score out of 100, the list of findings and a reset button |
| Open fix PR | The draft change as a diff, a reviewer note and the check results |
| Repo files | The Terraform as it stands after merges |
| Eval | Per-rule results on a labelled set |

The seven rules cover public buckets, bucket encryption, wildcard IAM policies, open role trust, open admin ports, key rotation and GuardDuty. Each finding names a SOC 2 control.

## How the AI is kept honest

A model writes the reviewer note and, on request, proposes IAM actions.

- **Code decides what is a finding and writes the fix.** Fixes are fixed edits to the Terraform text. Limit: the reader skips a policy written with jsonencode, and counts a GuardDuty detector as enabled even when set to false.
- **A draft must pass the gate before the approve button appears.** The finding must be gone, no rule may newly flag a resource, policy JSON must still parse and the change must be small. Merging runs the gate again. Limit: the gate uses the same scanner, so it shares its blind spots.
- **No usage record, no guessed permissions.** The bot files an exception request. Limit: the usage record here is invented.
- **The note is screened before it is shown.** Long text, backticks and the word "approved" get a template instead. Limit: a wrong note can still pass.

![A too-broad proposal stopped by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aws-posture-fix-pr-bot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> S[Node server]
  S --> H[Repo reader and rules]
  H --> F[Fix writer]
  F --> G[Gate]
  S -.optional.-> M[Model endpoint]
  M -.proposed actions.-> F
  M -.note.-> N[Note screen]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 20, no runtime dependencies |
| Page | HTML, CSS and JavaScript files |
| State | In memory |
| AI | A call, when configured, to a `/v1/chat/completions` endpoint |
| Tests | The Node test runner |

## Run it

Use Node 20. On Node 22, `npm test` fails to find the tests.

```bash
cd projects/aws-posture-fix-pr-bot
npm ci
npm test
npm run eval
npm run build && npm start   # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` before `npm start`. The request sends no key and no model name. Without it the notes come from a template.

## Technical details

| File | What it does |
|---|---|
| `src/hcl.ts` | Line-based Terraform reader that keeps line numbers |
| `src/rules.ts` | Rules and scoring |
| `src/fixes.ts` | One fix per rule |
| `src/pr.ts` | The gate |
| `src/llm.ts` | Model calls, note screen and action-list parsing |

- **Score:** 100 minus 10 for each critical finding, 6 for high, 3 for medium and 1 for low, down to 0.
- **Privacy:** with a model, the finding, the change summary, a resource's description tag if it has one, and the visitor's address go to the endpoint. A proposal request sends the role name and its current and logged actions.
- **Limits:** each session gets 14 model calls, counted afresh after **Reset repo** or when the server drops an old session, and the server keeps up to 300 sessions.
- **Failures:** if the note call errors or takes over 50 seconds, you get the template note. A failed proposal opens no pull request.
- **Eval:** 19 labelled cases with near misses and an injected tag. It fails if a rule misfires or a fix does not pass the gate.
- **Not included:** a real AWS or repository connection.
