# Clinical Release Gate Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-release-gate-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core on .NET 8](https://img.shields.io/badge/ASP.NET_Core-.NET_8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A change to clinic software needs a yes from engineering, testing, security, privacy and a
clinician before it ships. This app takes the facts about one release and checks them against
16 rules. It answers block, review, pass or needs info, and says what to fix.

**Live demo: [clinical-release-gate-desk.demo.tanglement.ai](https://clinical-release-gate-desk.demo.tanglement.ai)**

All releases and facts are invented, and there is no patient information.

![A release that is blocked, with the rule that failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-release-gate-desk/docs/main.webp)

## Try it

1. Open the page. A release that meets each rule is loaded and checked, and the verdict is PASS.
2. Press **AI draft, no clinician review**. The verdict is BLOCK, because rule R11 failed. The text below says why and what to do.
3. Press **Facts missing (the gate abstains)**. The verdict is NEEDS-INFO, and three rules have no fact to check.
4. Press **All gates met**. In the **Facts** box change `phi_log_findings` from 0 to 1, then press **Run the check**. The verdict turns to BLOCK on rule R5.
5. Press **Run the labelled-case eval**. The gate's verdict is compared with the expected one for 18 cases.

## What it does

| Part of the page | What it is for |
|---|---|
| Pick a case | Choose one of 18 sample releases, or press a guided button |
| Facts | Edit the release facts as JSON and run the check again |
| Review history | The last 20 checks, with verdict and failed rules |
| Eval | Recall and precision for each kind of verdict |

## How the AI is kept honest

- **Code decides the verdict.** The model is called afterwards, and only to explain a block or a review. A test reply that began with "PASS" left the verdict at BLOCK. The rules trust the facts typed in, and nothing checks that those are true.
- **Missing facts stop the decision.** If a rule has no fact, the answer is needs info, even when another rule has failed. A wrong kind of value is caught only for rules that compare numbers. Text in a yes or no field counts as a failure.
- **Model citations are checked.** The check reads only rule numbers written like `[R11]`. A reply is marked "rejected" if it has none, or if one of them did not fail. A rule named in another way, such as R5 or `[R11, R5]`, is not read. Meaning is not checked either: a wrong sentence with the right number is marked "verified". A rejected reply is still shown.
- **It works without a model.** Each result comes with a text written by code from the rules. The box that asks for a model explanation is switched off when no gateway is set.

![The labelled cases with the expected and actual verdicts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-release-gate-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Minimal API]
  A --> C[Rule check]
  R[spec.json: 16 rules, 18 cases] --> C
  C -->|verdict| D[(SQLite history)]
  C -->|block or review only| M[Optional model gateway]
  M --> V[Citation check] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, ASP.NET Core minimal API on .NET 8 |
| Data | Entity Framework Core with SQLite |
| Model | Used only when `LLM_GATEWAY_URL` names a gateway |
| Page | One static HTML page |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. No key is needed.

```bash
cd projects/clinical-release-gate-desk
dotnet test tests/ReleaseGate.Tests
export ASPNETCORE_URLS=http://127.0.0.1:8080
dotnet run --project src/ReleaseGate.Api
```

Then open http://127.0.0.1:8080.

## Technical details

- **Model:** the app posts to `/v1/chat/completions` at the gateway address. It sends no key and no model name, so the gateway must choose the model.
- **Privacy:** there is no sign-in, and visitors share the history. It stores the case title, verdict, rule numbers and time, not the facts. If you ask for a model explanation, the case title, verdict and failed rules with their values go to the gateway, along with the visitor address passed on by the proxy.
- **Data:** the rules and cases are in `src/ReleaseGate.Api/spec.json`. History goes to `reviews.db`, or to the SQLite connection string in `REVIEWS_DB`. If a save fails, the check still answers.
- **Eval:** the expected verdicts are stored next to the rules. A perfect score shows the rules do what was intended. It says nothing about real releases.
- **Tests:** they cover the 18 cases, missing and mistyped facts, the citation check, a failing gateway and the page.
- **Not included:** sign-in, links to a build or ticket system, and a record of who approved a release.
