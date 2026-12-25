# Identity and access posture review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://identity-access-posture-review-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET_Core-512BD4)](https://learn.microsoft.com/aspnet/core/)

The team that looks after a company's sign-in system has to check it before making changes:
who lacks a second sign-in step, who holds admin rights, how fast leavers lose access. This
app checks a set of figures against written rules and says block, review, pass or needs-info.

**Live demo: [identity-access-posture-review-demo.tanglement.ai](https://identity-access-posture-review-demo.tanglement.ai)**

The tenants are invented and no real directory is contacted.

![A blocked tenant with the rule table and the explanation](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-access-posture-review/docs/main.webp)

## Try it

1. Open the page. A healthy tenant is loaded and the verdict reads PASS.
2. Press **MFA gap**, then **AI decides, no person**. Both are blocked, and the rule table shows which figure failed.
3. Press **MFA not measured: abstain**. The verdict is NEEDS-INFO.
4. Press **MFA gap**, tick **also ask the shared free model**, then **Run the check**. When the model answers, its explanation appears with its tier and a "verified" or "rejected" label.
5. Press **Run the labelled-case eval** for recall and precision in each of the four verdict classes.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Load a sample tenant |
| Facts box | Shows the figures as JSON that can be edited and checked again |
| Rule table | Status and evidence for each of 14 rules |
| Explanation | A fixed text naming up to three failed rules, or each rule with a missing figure, plus an optional model text |
| Eval | Runs the 21 labelled cases and reports per class |

## How the AI is kept honest

- **The verdict comes from code.** The 14 rules are data in `spec.json`, and the model has no way to change the result. The rules are only as right as the figures typed in.
- **A missing figure is not guessed.** It gives needs-info, even when another rule fails. Text in a number field counts as missing. Text in a yes or no field counts as a failure.
- **The model is asked only about problems.** It is not called when the verdict is pass or needs-info.
- **Citations are checked.** A model text is marked rejected if it has no rule id alone in square brackets, such as [R1], or if one of those ids is a rule that did not fail. Ids written any other way are not checked. The text is still shown, and what it says is not otherwise checked.
- **The labelled cases guard the rules.** A test fails if the overall score drops below `baseline.json`. The cases were written for these rules, so the score shows the rules still match them and says nothing about real tenants.

![A model explanation with its verification label](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/identity-access-posture-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] -->|JSON| A[ASP.NET Core API]
  A --> C[Rule check]
  C --> R[spec.json rules]
  C --> O[Fixed explanation]
  A -.->|optional| G[Model gateway]
  G -.-> V[Citation check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | C#, ASP.NET Core minimal API |
| Screen | One plain HTML page |
| Model | An HTTP gateway, optional, set by `LLM_GATEWAY_URL` |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK.

```bash
cd projects/identity-access-posture-review
dotnet test tests/IdentityPosture.Tests
ASPNETCORE_URLS=http://localhost:8080 dotnet run --project src/IdentityPosture.Api
```

Then open http://localhost:8080 in a browser. Without `LLM_GATEWAY_URL` the model box is greyed out.

## Technical details

- **Leaver rule:** the limit is strict. An account disabled after 24 hours exactly fails, although the rule title says "within 24 hours".
- **Cases:** 21 labelled cases: 10 block, 6 review, 2 pass and 3 needs-info.
- **Routes:** `GET /health`, `/api/config`, `/api/cases`, `/api/rules`, `/api/eval` and `POST /api/check`.
- **Privacy:** there is no sign-in and no database. A model call also sends the visitor's forwarded address to the gateway.
- **Not included:** reading a real directory.
