# Cross-team engineering standards review

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8.0-512bd4.svg)](https://dotnet.microsoft.com)

A technical lead's review of one financial-software platform: are changes reviewed and tested, is the build enforcing the shared standards, is reliability on target, and does a problem that spans several teams have one owner and a decision. Built in C# on ASP.NET Core.

**Live demo:** https://cross-team-engineering-standards-review-demo.tanglement.ai (all data is made up)

## What it shows

- **Setting standards and review process.** Rules for two-person review of regulated modules, review coverage, enforced code analyzers, test coverage and flaky tests. Each failed rule says what to change.
- **Reliability and performance.** Change failure rate, availability against a 99.9% target, p95 latency, migrations rehearsed on production-sized data, and audit-log coverage of every change to regulated records.
- **Owning a problem that spans teams.** A cross-team problem needs one named owner, must not stay open past 14 days, and needs a written architecture decision. A case with no owner blocks; a case with the owner and age unknown abstains.
- **The stack.** C# 12 and ASP.NET Core 8, the same family as .NET compliance platforms on Azure.

## Try it (about 3 minutes)

1. Open the live page. A healthy platform is loaded and checked.
2. Press the guided buttons in order: Unreviewed merges; Cross-team problem, no owner; Ownership unknown (the review abstains).
3. Edit one number in the JSON box and press "Run the check" to watch a verdict change.
4. On a blocked case, tick "also ask the shared free model". The page labels which model tier answered and whether its answer was verified or rejected.
5. Press "Run the labelled-case eval" for per-class numbers.

## Why it is built this way

- Code decides, the model narrates: rules are plain data in `spec.json`, and the same input always gives the same verdict.
- Missing facts produce "needs-info", not a guess.
- The model's explanation is rejected if it cites a rule that did not fail.
- Every sample case has a label, and the tests fail if accuracy drops below `baseline.json`.

## Technical details

- C# 12, ASP.NET Core 8 minimal API, plain HTML front end, one container, no database, about 128 MB.
- `Core.cs`: rule operators (lt, le, gt, ge, eq, ne, in, notin), verdict ordering (needs-info, block, review, pass), citation check. `Explain.cs`: client for the shared LLM gateway (`LLM_GATEWAY_URL`, optional). `Evaluate.cs`: labelled-case eval.
- Endpoints: `GET /health`, `/api/config`, `/api/cases`, `/api/rules`, `/api/eval`, `POST /api/check`.
- Rules: 13. Labelled cases: 18 (block, review, pass, needs-info).
- Run: `dotnet run --project src/StandardsReview.Api`. Tests: `dotnet test tests/StandardsReview.Tests`.
