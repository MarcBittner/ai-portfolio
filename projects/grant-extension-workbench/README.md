# Grant award extensions for Dynamics 365

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://grant-extension-workbench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![Dataverse SDK](https://img.shields.io/badge/Dataverse_SDK-1.2-742774)](https://www.nuget.org/packages/Microsoft.PowerPlatform.Dataverse.Client)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)

A public grants office must not award more than a program holds, or let the person who keyed in an
application approve it. Standard product settings cover part of that. This demo shows the rest as C#
plug-ins and a custom API, with the reason each one was written.

**Live demo: [grant-extension-workbench-demo.tanglement.dev](https://grant-extension-workbench-demo.tanglement.dev)**

All organizations, people and amounts are invented. The plug-ins use the real Dataverse SDK types, and
run here on a small stand-in for the platform, not on a Dynamics 365 environment.

![Applications, a refused award and the plug-in trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grant-extension-workbench/docs/apps.webp)

## Try it

1. On **Applications**, press **Approve award** on Maple Township, then on Cedar Valley Library District. Each shows Awarded with four payments.
2. Press **Approve award** on Harbor Food Cooperative. It is refused because 65,000 is left, and **What ran** shows the trace and "rolled back".
3. Press **Approve award** on Pine Ridge Arts Trust. Morgan entered it, so Morgan cannot approve it.
4. Clear **Custom extensions on** and approve Harbor again. It goes through and the program shows "Over budget by 15,000". Press **Reset sample data**.
5. Open **New application**. The form warns that 150000 is above the ceiling. Press **Save** and the plug-in refuses it too.

## Screens

| Screen | What it does |
|---|---|
| Applications | Program balances, approvals, payment schedules and the steps that ran |
| New application | A form with a client script that warns, and server rules that decide |
| Fit-gap | Nine requirements, each built as configuration or code, with the reason |
| Plug-in checks | Ten scenarios run against fresh sample data, with the message each returned |

## Why it is built this way

- **Configuration comes first.** Required columns, the matching-funds rule, the alternate key and region security stand in for product settings. The limit: here they are emulated in `Platform.cs`, and the email flow is listed but not run.
- **The server decides, the form only warns.** `grt_application.form.js` flags a high amount early. The same rule is enforced by `ApplicationRulesPlugin`, which an import or API call would also reach in a registered environment.
- **A refused approval leaves no half-written award.** The stand-in restores the records when a plug-in throws. In Dataverse the platform transaction does this for synchronous steps.
- **Approval is a custom API, not a button on a status field.** `grt_ApproveAward` checks role, author, status and remaining budget, and returns the existing award if it is sent twice.
- **Errors do not leak internals.** An unexpected exception becomes a reference number, the correlation id, and the trace records the exception type. The limit: the demo shows the trace to the visitor, where production would send it to plug-in trace logs.

![The form script warning and the server refusal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grant-extension-workbench/docs/new.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser and form script] --> A[ASP.NET Core API]
  A --> P[Platform stand-in: pipeline, transaction, security]
  P --> R[ApplicationRulesPlugin]
  P --> C[grt_ApproveAward]
  C --> D[DisbursementSchedulePlugin]
  P --> M[(In-memory tables, one copy per visitor)]
```

## Stack

| Layer | Choice |
|---|---|
| Extensions | C# on .NET 8, `IPlugin` and SDK types from `Microsoft.PowerPlatform.Dataverse.Client` |
| Client script | JavaScript written against the `formContext` methods |
| Web | ASP.NET Core minimal API, plain HTML and CSS |
| Tests | xUnit, including the page's ten scenarios and two API checks |

## Run it

Needs the .NET 8 SDK.

```bash
dotnet test tests/Grants.Tests
dotnet run --project src/Grants.Web
```

Open the address that `dotnet run` prints.

## Technical details

- **Registration on a real environment:** `ApplicationRulesPlugin` on PreOperation of Create and Update of `grt_application`, with a pre-image named `PreImage`; `ApproveAwardApi` as the main operation of the custom API; `DisbursementSchedulePlugin` on PostOperation of Create of `grt_award`. Dataverse plug-in assemblies target .NET Framework, so these sources would be built for that target and signed or packaged first. That build is not included.
- **Concurrency:** the custom API updates the opportunity row before it sums awards, so a second approval would wait on that row lock in Dataverse. The stand-in runs one request at a time per visitor.
- **Data:** each visitor gets a private in-memory copy, kept until 200 newer visitors arrive or the server restarts. A copy holds at most 30 applications.
- **Sign-in:** the user picker is for the demo. It is not authentication.
- **Not included:** Power Apps screens, a Power Automate flow, Azure Functions, Application Insights and solution packaging.
