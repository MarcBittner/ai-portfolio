# Engineering metrics and AI-first governance review

A director of engineering's weekly review of one team: delivery metrics, reliability, AI-assisted development governance and tenant safety, checked against an operating bar. Built in C# on ASP.NET Core.

**Live demo:** https://eng-metrics-ai-governance-review.demo.tanglement.ai (all data is made up)

## Why this fits a Director of Engineering role on a .NET payroll and HR platform

- **Owning engineering metrics end to end.** The bar covers DORA measures (deploy frequency, change failure rate, time to restore, lead time), CI speed, weekly metric reviews and per-team SLOs, and it says which standard a team misses and what to change.
- **AI-first engineering with governance.** Rules for human review of AI-written code, evaluation of AI-assisted pull requests and tracking AI tooling cost per team, so adoption is measured on throughput, quality and cost rather than assumed.
- **Multi-tenant, compliance-sensitive systems.** A release-gate rule requires cross-tenant isolation tests.
- **Leading managers.** A manager span rule (4 to 8) and a platform and debt capacity reserve keep the review about teams and systems, not individual scores.
- **The stack.** C# and ASP.NET Core 8, the same family as the .NET and SQL Server platforms the role runs.

## Try it (about 3 minutes)

1. Open the live page. A healthy team is loaded and checked.
2. Press the guided buttons in order: High failure rate; AI code, no human review; No DORA data (the review abstains).
3. Edit one number in the JSON box and press "Run the check" to watch a verdict change.
4. On a blocked case, tick "also ask the shared free model". The page labels which model tier answered and whether its answer was verified or rejected.
5. Press "Run the labelled-case eval" for per-class numbers.

## Why it is built this way

- Code decides, the model narrates: rules are plain data in `spec.json`, and the same input always gives the same verdict.
- Missing facts produce "needs-info", not a guess.
- The model's explanation is rejected if it cites a rule that did not fail.
- Every sample case has a label, and the tests fail if accuracy drops below `baseline.json`.

## Technical details

- C# 12, ASP.NET Core 8 minimal API, plain HTML front end, one container, no database, about 256 MB.
- `Core.cs`: rule operators (lt, le, gt, ge, eq, ne, in, notin), verdict ordering (needs-info, block, review, pass), citation check. `Explain.cs`: client for the shared LLM gateway (`LLM_GATEWAY_URL`, optional). `Evaluate.cs`: labelled-case eval.
- Endpoints: `GET /health`, `/api/config`, `/api/cases`, `/api/rules`, `/api/eval`, `POST /api/check`.
- Rules: 13. Labelled cases: 18 (block, review, pass, needs-info).
- Run: `dotnet run --project src/EngMetrics.Api`. Tests: `dotnet test tests/EngMetrics.Tests`.
