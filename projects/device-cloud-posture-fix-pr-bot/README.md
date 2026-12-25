# Cloud security fix desk for a medical device team

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://device-cloud-posture-fix-pr-bot.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A team that makes wearable therapy devices keeps patient data in cloud storage, set up from
configuration files. This app reads those files, lists security gaps, ranks those on
patient data first in a priority list, and drafts fixes for a person to approve.

**Live demo: [device-cloud-posture-fix-pr-bot.demo.tanglement.ai](https://device-cloud-posture-fix-pr-bot.demo.tanglement.ai)**

The repository, usage log and pull requests are invented and held in memory. No real cloud account is touched.

![The findings list with a score and the gap analysis table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-cloud-posture-fix-pr-bot/docs/main.webp)

## Try it

1. Read the **Gap analysis** table, then press **Download written summary**.
2. Select the finding IAM-001 for "ci_deployer" and press **Open fix PR**. You see a diff, five passing checks and a score change from 40 to 46.
3. Press **Approve and merge**. The finding disappears and the score is 46.
4. Select the finding S3-001 for the "site" bucket and press **Ask the bot**. No fix is drafted. The bucket is tagged as public on purpose.
5. Press **Reset repo**, select "ci_deployer" again and press `Simulate a bad proposal (s3:*)`. The gate fails and there is no approve button.

## What it does

| Part | What it does |
|---|---|
| Findings list | Seven kinds of check on the Terraform, a score, and a patient data label |
| Fix PR | A diff written by code, the result of each check, and a reviewer note when the gate passes |
| Gap analysis | Each check with its HIPAA reference and, where one matches, a CIS AWS one, plus priorities and a download |
| Repo files | The sample Terraform as it stands after merges |
| Eval | Scanner results on a labelled set of small cases |

The seven checks are: a bucket with a public access setting or no public access block, a bucket without default encryption, a policy allowing all actions, or all of one service's, on every resource, a role anyone can assume, an admin port open to the internet, a key without rotation, and no threat detector (GuardDuty) declared.

## How the AI is kept honest

- **Code finds the problems and writes the fixes.** A model only writes a short reviewer note and, if you press `Let the model propose the actions`, proposes a permission list. Limit: it needs a model gateway; without one the note comes from a template.
- **A proposed permission list has to match the usage log.** An extra action or a missing one fails the gate. Limit: the prompt shows the model that log, so this tests copying, not judgement.
- **A note is screened before you see it.** It is replaced by template text if it is over 360 characters, contains a backtick or a lower-case http link, or uses words such as "approved" or "safe to ignore". Limit: this is a short pattern list. "approves" and a "www." link pass, and truth is not checked.
- **Approving runs the gate again.** The server rebuilds the fix against the current files and answers 409 if a check fails. Limit: there is no sign-in, and an approve request merges a fix even if nobody opened it.

![A simulated bad permission list failing the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-cloud-posture-fix-pr-bot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S --> R[Scanner] --> F[Fix writer] --> G[Gate]
  S --> M[(Sample files in memory)]
  S -. optional .-> L[Model gateway]
  L --> C[Note screen and action check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 20, using the built-in `node:http` module |
| Page | Plain HTML, CSS and JavaScript |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, not required |
| Data | Sample configuration files and a usage log in the source. Each visitor session gets its own copy of the files |
| Tests | The Node test runner |

## Run it

Needs Node 20. From the repository root:

```bash
cd projects/device-cloud-posture-fix-pr-bot
npm ci
npm run eval
npm run build
export LLM_GATEWAY_URL=   # optional: base address of a chat gateway
npm start
```

Then open http://localhost:8080.

## Technical details

- **Gate:** the finding is gone on a new scan, no new finding appears, at most 40 lines change, only the finding's file or `guardduty.tf` changes, and for permission fixes the actions equal those used in the last 90 days.
- **Scanner limits:** it is a line-based reader of a small part of Terraform. A public access block passes even with a setting turned off, a switched-off detector passes, and an admin port open over IPv6 is not reported.
- **Coverage:** the report covers these checks only. It is not a compliance attestation.
- **Sessions:** held in memory, at most 300. Each has 14 model calls until **Reset repo** starts a new count.
- **Eval:** 19 labelled cases. The fixes tried on them pass the gate, 11 of 11.
- **Tests:** `npm test` on Node 20 currently reports 19 passing and one failing. The failure is a page-text check that expects older wording.
- **Not included:** a real cloud account, a real repository, or a connection to a build pipeline.
