# HIPAA and CIS gap analysis with fix pull requests

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hipaa-posture-fix-pr-bot.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-20-339933?logo=nodedotjs&logoColor=white)

Teams holding patient data need to know which security gaps matter first. This demo reads Terraform code, lists gaps with HIPAA references and, for most, CIS ones, puts patient
data at the top and drafts small fixes for a person to approve.

**Live demo: [hipaa-posture-fix-pr-bot.demo.tanglement.ai](https://hipaa-posture-fix-pr-bot.demo.tanglement.ai)**

The cardiology platform, its Terraform, usage log and "pull requests" are invented.

![The gap analysis and a drafted fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hipaa-posture-fix-pr-bot/docs/main.webp)

## Try it

1. The score reads 40. Read the table under **Gap analysis**, then press **Download written summary** to get `gap-analysis.md`.
2. Select IAM-001 for `ci_deployer` and press **Open fix PR**. Read the diff and checks, then press **Approve and merge**. The score rises to 46.
3. Select S3-001 for the `site` bucket and press **Ask the bot**. You get an exception request, not a change. IAM-001 on `legacy_batch` does the same, because it has no usage record.
4. Press **Reset repo**, select `ci_deployer` again and press `Simulate a bad proposal (s3:*)`. The gate fails it and no approve button appears.
5. Press **Let the model propose the actions**. If the list does not match the log, no approve button appears.

## What it does

| Part | What it does |
|---|---|
| Posture score | A score out of 100, the list of findings and **Reset repo** |
| Finding detail | The draft change as a diff, a reviewer note and the check results |
| Gap analysis | HIPAA 45 CFR references, CIS AWS 1.4 ones where matched, and open counts |
| Immediate priorities | Open findings, patient data first, then by severity |

The seven checks cover public buckets, bucket encryption, wildcard IAM policies, open role trust, open admin ports, key rotation and GuardDuty.

## How the AI is kept honest

A model writes the reviewer note and, on request, proposes IAM actions.

- **Code decides what is a finding and writes the fix.** Limit: the reader skips a policy written with jsonencode, and accepts a GuardDuty detector set to false.
- **A draft must pass the gate before the approve button appears.** The finding must be gone, no rule may newly flag a resource, policy JSON must still parse and the change must be small. Limit: the gate uses the same scanner, so it shares its blind spots.
- **Patient data is ranked first.** Findings on resources the reader marks as patient data sort to the top. Limit: an untagged policy that could reach that data is not marked.
- **The note is screened before it is shown.** Long text, backticks and the word "approved" get a template instead. Limit: a wrong note can still pass.

![A too-broad proposal stopped by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hipaa-posture-fix-pr-bot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> S[Node server]
  S --> H[Repo reader and rules]
  H --> F[Fix writer]
  F --> G[Gate]
  H --> R[Gap report]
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

## Run it

Use Node 20. On Node 22, `npm test` fails to find the tests.

```bash
cd projects/hipaa-posture-fix-pr-bot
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
| `src/rules.ts` | Checks, HIPAA and CIS references, scoring |
| `src/gap.ts` | Gap table, priority order and written summary |
| `src/fixes.ts` | One fix per rule |
| `src/pr.ts` | The gate |
| `src/llm.ts` | Model calls, note screen and action-list parsing |

- **Score:** 100 minus 10 for each critical finding, 6 for high, 3 for medium and 1 for low, down to 0.
- **Privacy:** with a model, the finding, the change summary, a resource's description tag if it has one, and the visitor's address go to the endpoint. A proposal request sends the role name and its current and logged actions.
- **Limits:** each session gets 14 model calls, counted afresh after **Reset repo** or when the server drops an old session, and the server keeps up to 300 sessions.
- **Failures:** if the note call errors or takes over 50 seconds, you get the template note. A failed proposal opens no pull request.
- **Eval:** 19 labelled cases with near misses and an injected tag. It fails if a rule misfires or a fix does not pass the gate.
- **Not included:** a real AWS or repository connection. The summary is not a compliance attestation.
