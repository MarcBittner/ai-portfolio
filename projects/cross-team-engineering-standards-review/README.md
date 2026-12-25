# Cross-team engineering standards review: block, review or pass

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cross-team-engineering-standards-review-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)

A technical lead has to judge whether one financial software platform is safe to change. Are
changes reviewed and tested, is reliability on target, and does a problem shared by several
teams have an owner? This app checks those facts against written rules and names what fails.

**Live demo: [cross-team-engineering-standards-review-demo.tanglement.ai](https://cross-team-engineering-standards-review-demo.tanglement.ai)**

The teams, cases and numbers are invented.

![A platform state checked rule by rule, with its verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-team-engineering-standards-review/docs/main.webp)

## Try it

1. The page opens on a healthy platform, already checked. Press **Unreviewed merges**. The verdict is BLOCK, with the rule and a fix.
2. Press **Cross-team problem, no owner**, then **Ownership unknown: abstain**. The first blocks. The second says NEEDS-INFO.
3. Press **Healthy platform**, change `test_coverage_pct` to `70` in the **Facts** box and press **Run the check**. The verdict becomes REVIEW.
4. If the server has a model set up, tick **also ask the shared free model**, then press **Unreviewed merges**. The model's reply is shown as verified or rejected. If the gateway answers with an error status, the page says why the model was not used.
5. Press **Run the labelled-case eval** to see the result for each sample case.

## What it does

| Part | What it does |
|---|---|
| Pick a case | A list of sample platform states and four guided buttons |
| Facts | The case as JSON that you can edit |
| Run the check | The button that asks for a verdict on the facts |
| Eval | Recall and precision by verdict over the labelled cases |

## How the AI is kept honest

- **Code decides the verdict.** The rules are data in `spec.json`, and the model is asked only after the verdict is set. Nothing proves the facts you type.
- **A missing fact stops the decision.** Such a check ends in needs-info. This also covers a case where another rule already fails, so a blocking fault can sit behind needs-info.
- **The model's cited rules are checked.** A reply with no rule id alone in square brackets, such as R8, or with such an id that did not fail, is marked rejected and still shown. Ids written another way are not checked. The advice itself is not checked, so a wrong fix with a right id is marked verified.
- **Sample cases guard the rules.** A test fails if accuracy over the 18 labelled cases drops below the value in `baseline.json`. Cases and rules sit in one file, so this says nothing about real platforms.

![A blocked case with the explanation under the rule table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-team-engineering-standards-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[ASP.NET Core API]
  A --> R[Rule checks]
  S[spec.json rules and cases] --> R
  A -->|block or review, if asked| G[Model gateway, optional]
  G --> V[Citation check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, .NET 8, ASP.NET Core minimal API |
| Rules and cases | `spec.json`, built into the program |
| AI | An HTTP gateway named by `LLM_GATEWAY_URL` |
| Page | One static HTML file |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. The page is then at http://localhost:5000.

```bash
cd projects/cross-team-engineering-standards-review
dotnet test tests/StandardsReview.Tests
dotnet run --project src/StandardsReview.Api
```

Set `LLM_GATEWAY_URL` to use a model. The app posts to `/v1/chat/completions` under that address, with no API key and no model name. Without it the checkbox is greyed out.

## Technical details

- **Privacy:** there is no sign-in and no database. With the model ticked and a verdict of block or review, what the gateway is sent includes the failing rules and their values, with text you typed into a true-or-false fact. It also receives the first `x-forwarded-for` address, if there is one, as `x-visitor-id`.
- **Rules:** 13, each marked block or review. With no fact missing, a failing block rule gives block, and otherwise a failing review rule gives review.
- **Sample cases:** 18, with 7 block, 7 review, 2 pass and 2 needs-info.
- **Routes:** `GET /health`, `/api/config`, `/api/cases`, `/api/rules`, `/api/eval` and `POST /api/check`.
- **Tests:** 17 xUnit tests cover the labelled cases, missing and wrong-type facts, the citation check and the API.
- **Not included:** reading facts from a repository or build system, and keeping a history of checks.
