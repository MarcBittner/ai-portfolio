# Clinical feature release gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/clinical-release-gate-desk-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/clinical-release-gate-desk-ci.yml)
[![.NET 8](https://img.shields.io/badge/.NET-8.0-512bd4.svg)](https://dotnet.microsoft.com)

A change to a behavioral-health practice-management app (scheduling, progress notes, billing, telehealth) is checked at release against what each partner has to sign off: engineering review and tests, QA, security, privacy and compliance, UX. Built in C# on ASP.NET Core 8 with Entity Framework Core.

**Live demo:** https://clinical-release-gate-desk.demo.tanglement.ai (all data is made up, no patient information)

## What it shows

- **Release readiness across the whole lifecycle.** Estimate recorded, two reviewers, changed-line test coverage, integration tests against the database, QA, rollback and feature flag, performance budget. Each rule says why it exists and what to do.
- **Partners, not only engineers.** Security and privacy sign-offs, a clinician walkthrough, an accessibility check. A missing sign-off blocks the release.
- **Patient-data safety in code.** Patient identifiers in logs, authorization tests for new endpoints, an audit entry on every note read, and a required clinician review of any AI-drafted note text.
- **AI used with guardrails.** The model only explains a verdict. Its answer is rejected if it cites a rule that did not fail. Missing facts produce "needs-info", never a guess.
- **A data-access component.** Every check is saved with EF Core to SQLite and listed on the page.

## Try it (about 3 minutes)

1. Open the live page. A change that meets every gate is loaded and checked: PASS.
2. Press the guided buttons: AI draft, no clinician review (BLOCK, rule R11); Migration with no rollback (REVIEW, R12); Facts missing (NEEDS-INFO, the gate abstains).
3. Edit one value in the JSON box and press "Run the check" to watch the verdict change.
4. Press "Show the last 20 checks" to see the saved history.
5. Press "Run the labelled-case eval" for per-class numbers.

## Technical details

- C# 12, ASP.NET Core 8 minimal API, EF Core 8 with SQLite, plain HTML front end, one container, about 128 MB.
- `Core.cs`: rule operators (lt, le, gt, ge, eq, ne, in, notin), verdict order (needs-info, block, review, pass), citation check. `Store.cs`: EF Core model and history. `Explain.cs`: client for an optional shared LLM gateway (`LLM_GATEWAY_URL`). `Evaluate.cs`: labelled-case eval with per-class recall and precision.
- Endpoints: `GET /health`, `/api/config`, `/api/cases`, `/api/rules`, `/api/eval`, `/api/reviews`, `POST /api/check`.
- Rules: 16. Labelled cases: 18 (8 block, 6 review, 2 pass, 2 needs-info). Tests fail if accuracy drops below `baseline.json`. The labels were written by hand from the intended failure in each case.
- Run: `dotnet run --project src/ReleaseGate.Api`. Tests: `dotnet test tests/ReleaseGate.Tests`.
