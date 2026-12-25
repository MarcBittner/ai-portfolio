# AI-assisted delivery and defect-triage desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-dlc-defect-triage-delivery-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-512BD4)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)

An engineering manager answers for a team that builds software for ambulance and hospital
records. Is AI-written work checked by people, are customer defects handled fast, and is
patient data protected? This page checks a team's numbers against 16 written rules and shows
which ones fail.

**Live demo: [ai-dlc-defect-triage-delivery-desk.demo.tanglement.ai](https://ai-dlc-defect-triage-delivery-desk.demo.tanglement.ai)**

All teams and numbers are invented.

![A team's facts, the verdict and the rule table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-dlc-defect-triage-delivery-desk/docs/main.webp)

## Try it

1. Open the live page. The healthy team is already loaded and reads PASS.
2. Press **AI code, no human review**, **Severity-1 defect acknowledged late**, then **Patient data not encrypted**. Each reads BLOCK and shows the failed rule with its fix.
3. Press **No change-failure data: abstain**. The verdict is NEEDS-INFO, because a fact is missing.
4. Press **Healthy team**, change `change_failure_pct` in the **Facts** box to 20, and press **Run the check**. The verdict turns to BLOCK on rule R5.
5. Tick **also ask the shared free model to explain** and press **Run the check** again. When the model answers, its text appears with its tier and the word "verified" or "rejected".

## What it does

| Part | What it does |
|---|---|
| Run the check | Gives block, review, pass or needs-info, with a table of each rule, its status and the value seen |
| Run the labelled-case eval | Runs the 22 sample teams and shows recall and precision for each verdict |

The rules cover three areas: AI-assisted development, delivery and defect triage, and cloud
security for patient data.

## How the AI is kept honest

- **Code decides the verdict.** Each rule compares one fact with a fixed value, and the model is not asked. The limit: the rules and their thresholds are fixed in `spec.json`.
- **A missing fact gives needs-info.** A number that arrives as text does the same. The limit: needs-info wins over block, so one missing fact hides the block until it is filled in. A yes or no fact sent as text fails its rule.
- **Citations are checked.** The check reads ids written alone in brackets, such as [R5]. A reply with none, or with one that did not fail, is marked rejected. The limit: the rejected text is still shown, and ids written another way and the words themselves are not checked, so a wrong sentence can read "verified".
- **The model is asked only about failures.** From the page, it is called for block or review, and only when the box is ticked. The limit: the rule-based explanation above it covers the first three failed rules.

![A model explanation with its tier and the result of the citation check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-dlc-defect-triage-delivery-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[ASP.NET Core minimal API]
  A --> C[Rule check in Core.cs]
  S[spec.json rules and sample teams] --> C
  A -->|optional| G[Model service over HTTP]
  G --> V[Citation check]
```

## Stack

| Layer | Choice |
|---|---|
| API | C#, ASP.NET Core minimal API on .NET 8 |
| Page | One HTML file with an inline script |
| Rules and samples | JSON embedded in the build |
| AI | A chat completions service, if you set `LLM_GATEWAY_URL` |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. The command prints the local address to open.

```bash
cd projects/ai-dlc-defect-triage-delivery-desk
dotnet run --project src/DeliveryDesk.Api
```

To get model text, set `LLM_GATEWAY_URL` to a service that answers `/v1/chat/completions`
without a key or a model name, since the app sends neither. Without it the box is greyed out.

## Technical details

| Route | What it does |
|---|---|
| `POST /api/check` | Takes a `case_id` or your own `facts` |
| `GET /api/cases` | The sample teams and their facts |
| `GET /api/rules` | The rules |
| `GET /api/eval` | Scores the sample teams |
| `GET /health` | Health check with rule and case counts |

- **Privacy:** there is no database. When the model is asked, the service receives the failed rules with the values you typed, and the first address in the `x-forwarded-for` header.
- **Data:** the 22 sample teams are 10 block, 8 review, 2 pass and 2 needs-info. Their expected verdicts were written for these rules, so a full score shows the code still agrees with them, not that the rules are right.
- **Limits:** a reply from the model service with an empty list of choices makes the check request fail. A call that takes more than 100 seconds is given up.
- **Tests:** `dotnet test tests/DeliveryDesk.Tests` currently reports 15 passed and 1 failed. The failing test looks for a sample team that is no longer in `spec.json`.
- **Not included:** sign-in, saved history, or any link to real tickets, pipelines or code review tools.
