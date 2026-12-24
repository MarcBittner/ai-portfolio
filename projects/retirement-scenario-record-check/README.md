# Retirement Scenario Record Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://retirement-scenario-record-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A federal employee close to retirement asks two things: what will I get if I leave on this
date, and is my record right? This app compares three dates side by side, lists what is
missing or different in the record, and shows what each item is worth a month.

**Live demo: [retirement-scenario-record-check-demo.tanglement.dev](https://retirement-scenario-record-check-demo.tanglement.dev)**

All employees, records and pay figures are invented.

![Three retirement dates compared side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retirement-scenario-record-check/docs/main.webp)

## Try it

1. Press **Reset sample data**. The first employee is a claims examiner. Scenario A is reduced 25% for age, and the three filing buttons are off.
2. Under **2. Check your record**, press the button that says you have the deposit receipt. All three amounts rise, and Scenario A loses its age reduction.
3. Press the button that says you have the earnings and leave statement. The amounts rise again and the filing buttons turn on.
4. In Scenario C set **Survivor benefit** to **Full**, then press its filing button. A box names form SF 3107 and the documents to attach. Nothing is sent.
5. In **Employee** choose 100902. This record has a break from Mar 1989 to May 1993, with the amount a month it could add.

## What it does

| Part of the page | What it is for |
|---|---|
| Compare retirement dates | Three dates with the amount a month, the rule that applies and the steps behind it |
| Check your record | Gaps, unpaid deposits and pay differences, each with the document that settles it |

## Why it is built this way

- **Each item to fix has a price.** The app works out the pension with and without the fix, both at age 62, so the items can be compared. At another retirement date the difference is not the same.
- **The server refuses to prepare a filing while a blocking item is open.** Skipping the page and calling the API gets the same refusal. Temporary time that does not count is listed, but does not block. A blocking item closes when the employee says they have the document. No one looks at the document itself.
- **Each amount shows its steps.** Service time, average pay, the rate and the reductions are listed under the result. The rules are a simplified form of the published ones, and pay is assumed to stay the same until retirement.
- **A line with a bad date, number, plan code or service code is refused.** The parser names the line number instead of guessing. It does not check the deposit code: a letter other than a capital Y reads as not paid. Nor does it check whether a correctly written value is true.

![The record check with its two open items](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/retirement-scenario-record-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Minimal API]
  A --> P[Parser for the old record]
  A --> C[Record check]
  A --> N[Annuity rules]
  P --> C --> N
  D[(PostgreSQL: records, payroll, corrections)] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | C#, ASP.NET Core minimal API on .NET 8 |
| Data | PostgreSQL through Npgsql |
| Page | React 18 and TypeScript, built with Vite 5, styled with USWDS |
| Tests | xUnit, Vitest, React Testing Library and axe-core |

## Run it

Needs the .NET 8 SDK, Node 22 and an empty PostgreSQL database.

```bash
export DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/app
export ASPNETCORE_URLS=http://127.0.0.1:8080
cd projects/retirement-scenario-record-check/web
npm ci
npm test
npm run build -- --outDir ../src/Planner.Api/wwwroot
cd ..
dotnet test tests/Planner.Tests
dotnet run --project src/Planner.Api
```

Then open http://127.0.0.1:8080. An empty database gets the sample data at the first start.

## Technical details

- **Privacy:** there is no sign-in. Visitors share the data and can see each other's changes, so do not enter real details.
- **Rules covered:** the two federal plans, FERS and CSRS, with age and service rules, age reduction, sick leave, survivor benefit and the payment until age 62. Service is counted in 30-day months.
- **Limits:** one request takes up to three scenarios, with dates from today to 30 years ahead.
- **Data:** the old record is a fixed-width text file kept as it was, next to a separate payroll table. A correction is stored as a mark and applied when the page loads. The old record is not rewritten.
- **Tests:** they cover the annuity rules, the parser, the record check, the API against PostgreSQL, and the page with an accessibility check.
- **Not included:** sign-in, early or disability retirement, part-time service, future pay raises, cost-of-living changes, taxes and insurance. This is not official retirement advice.
