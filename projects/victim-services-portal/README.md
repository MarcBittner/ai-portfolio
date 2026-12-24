# A portal where crime victims follow their case

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://victim-services-portal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4?logo=dotnet&logoColor=white)](https://learn.microsoft.com/dotnet/csharp/)
[![ASP.NET Core](https://img.shields.io/badge/ASP.NET-Core-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/apps/aspnet)

A crime victim needs to know whether the accused is still held, when the next hearing is, and
where their compensation claim stands. This portal shows all three in English or Spanish.

**Live demo: [victim-services-portal-demo.tanglement.dev](https://victim-services-portal-demo.tanglement.dev)**

All people and cases are invented.

![A victim's case page with custody status, hearing and claim](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/victim-services-portal/docs/main.webp)

## Try it

The demo has one data set for all visitors, so another person can change what you see.

1. Press **Reset sample data**. The page opens for Maria Reyes, case VS-0142, with the accused in custody.
2. Under **File a compensation claim**, choose **Counselling**, type 450 and press **Submit claim**. Claim VC-1042 appears with an update for Maria.
3. Press **Advocate desk**, then **Send custody update**. The page reports two victims notified, and the plugin trace shows what ran.
4. In the row for VC-1042 press **In review**, then **Approved**. Press **Run query** to read the claims with FetchXML.
5. Press **My case**, then **Español**. The accused shows as released and the claim updates read in Spanish.

## Screens

| Screen | What it does |
|---|---|
| My case | Custody status, next hearing, case status, claim form, claims and updates |
| Advocate desk | Claim queue, a jail feed message, a FetchXML query box and the plugin trace |

## Why it is built this way

- **Claim rules live in plugins.** A new claim is checked for the person's own case, a known expense type and a date between the incident and today.
- **A release writes notices.** A jail message changes the custody status, and a plugin adds an update for each case linked to that person. Sending the same status again adds none. Nothing is emailed.
- **Claims move in fixed steps.** From received to in review, then approved or denied. A plugin rejects other moves.
- **The claim form comes from a definition.** Its field labels and expense types come from one place, in English and Spanish.

![The advocate desk after a custody update](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/victim-services-portal/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  V[Razor views] --> P[Portal and controllers]
  F[Jail XML message] --> P
  P --> O[In-memory data service]
  O --> L[Plugins by stage]
  L --> O
```

## Stack

| Layer | Choice |
|---|---|
| App | C# and ASP.NET Core MVC |
| Page | Bootstrap 5, with jQuery for the claim form |
| Data | An in-memory stand-in for Microsoft Dataverse, written for this demo |
| Tests | xUnit |

## Run it

Needs the .NET 8 SDK.

```bash
cd projects/victim-services-portal
dotnet test tests/VictimPortal.Tests
dotnet run --project src/VictimPortal.Web   # http://localhost:5000
```

## Technical details

- **Data layer:** create, update and retrieve, with plugin stages on create and update, and part of FetchXML. It does not use the Dataverse SDK.
- **Input:** XML with a document type definition is refused. Posted forms need an anti-forgery token.
- **Accessibility:** a skip link, labels on the claim fields and the page language attribute set from the chosen language. No formal audit was done.
- **Tests:** they cover the claim amount and ownership rules, workflow, the jail feed, FetchXML, the Spanish page and the token check.
- **Not included:** sign in (a person picker stands in for it), a database, email or text messages. Offense names stay in English. Data resets on restart.
