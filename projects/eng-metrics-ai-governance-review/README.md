# Weekly health check for a software team

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eng-metrics-ai-governance-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![C#](https://img.shields.io/badge/C%23-239120)
![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4?logo=dotnet&logoColor=white)
![.NET 8](https://img.shields.io/badge/.NET-8-512BD4)
![xUnit](https://img.shields.io/badge/tests-xUnit-555555)

Someone who runs an engineering team has to decide each week whether it is in good
shape: how often it ships, how often a release breaks, whether people check the code
that AI tools write. This app takes those facts, compares them with a fixed bar, and
says block, review, pass or needs-info.

**Live demo: [eng-metrics-ai-governance-review.demo.tanglement.ai](https://eng-metrics-ai-governance-review.demo.tanglement.ai)**

The teams and their numbers are invented.

![A verdict with the table of rules and the evidence for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eng-metrics-ai-governance-review/docs/main.webp)

## Try it

1. Open the page. A healthy team is already loaded and checked, and the verdict is PASS.
2. Press **High failure rate**. The verdict turns to BLOCK and rule R2 fails.
3. Press **AI code, no human review**, then **No DORA data: abstain**. The first is blocked on rule R11. The second answers NEEDS-INFO.
4. Press **Healthy team**. In **Facts**, change `ci_minutes` from 11 to 40 and press **Run the check**. The verdict turns to REVIEW on rule R5.
5. Press **Run the labelled-case eval**. A table shows how the rules score on the sample cases.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Pick a case | A list of sample teams, plus shortcut buttons |
| Facts | The numbers and yes or no answers for one team, open to editing |
| Run the check | Shows the verdict, a table of rules with evidence, and a written explanation |
| Eval | Compares the verdict for each sample case with its expected label |

The bar includes delivery speed and failures, time to restore service, build time,
review and cost tracking for AI-assisted work, spare capacity, team size per manager,
reliability targets and tests that keep customers' data apart.

## How the AI is kept honest

A model is optional. It is asked to explain a BLOCK or REVIEW verdict, when you tick
the box for it. The box is greyed out if no model address is set.

- **Code decides the verdict.** The rules are data in `spec.json`, and `Core.cs` works out the verdict before the model is asked. The limit: the rules judge what you type and do not check that a number is sensible. A negative restore time passes.
- **A missing fact holds back the decision.** If a rule's fact is not there, the verdict is needs-info, even when another rule already fails. The limit: a yes or no rule given the text "true" fails instead of asking.
- **The model's rule citations are checked.** A reply with no id written exactly like [R2], or with such an id for a rule that did not fail, is marked rejected. The limit: a rejected reply is still shown, meaning is not checked, and an id written any other way is not read.
- **There is an explanation without a model.** For BLOCK and REVIEW it is built from the reasons and fixes of up to three failing rules. The limit: some badly formed model replies leave the page stuck on "Checking...".
- **Sample cases guard the rules.** The tests fail if the score drops below the one in `baseline.json`. The limit: this shows the rules still give the expected labels, not that the bar is the right one.

![The labelled-case scores for each verdict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eng-metrics-ai-governance-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|facts as JSON| A[ASP.NET Core API]
  A --> R[Rule check in Core.cs]
  S[(spec.json rules and cases)] --> R
  A -.failing rules, optional.-> M[Chat completions endpoint]
  M -.reply.-> V[Citation check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | C# on ASP.NET Core, .NET 8 |
| Page | One HTML file with its script inline |
| Data | Rules and cases in a JSON file, no database |
| Model | A chat completions endpoint, used only if set |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK. Then open http://localhost:8080.

```bash
cd projects/eng-metrics-ai-governance-review
dotnet test tests/EngMetrics.Tests
dotnet run --project src/EngMetrics.Api --urls http://localhost:8080
```

To try a model, set `LLM_GATEWAY_URL` to the address of an endpoint that serves
`/v1/chat/completions`. The app sends it no API key and no model name.

## Technical details

- **Privacy:** there is no sign-in and no database. What is in **Facts** goes to the server. With the model box ticked, a BLOCK or REVIEW verdict sends the failing values to the model endpoint, with the caller's forwarded address if a proxy supplied one.
- **Input:** text that is not JSON gets an alert. JSON that is not a set of named facts can leave the page on "Checking...".
- **Data:** 13 rules and 18 labelled sample cases, fixed in `spec.json`.
- **Endpoints:** `GET /health`, `/api/config`, `/api/cases`, `/api/rules`, `/api/eval` and `POST /api/check`.
- **Tests:** they cover labels, missing and wrong-typed facts, the citation check, a failing model call and some HTTP routes.
- **Not included:** collecting metrics from real tools, saving a team's history, editing rules on the page.
