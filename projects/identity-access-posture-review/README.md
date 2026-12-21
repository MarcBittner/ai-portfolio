# Identity and access posture review

A weekly check of one directory tenant, the kind an identity platform team runs before a change window: MFA coverage, Conditional Access, admin rights, joiner-mover-leaver timing, credential storage, pipeline controls, recovery and AI-assisted access reviews. Each is checked against a written bar. Built in C# on ASP.NET Core.

**Live demo:** https://identity-access-posture-review.demo.tanglement.ai (all data is made up; no real directory is contacted)

## What it shows

- **Identity security controls.** Rules for MFA on every account, phishing-resistant sign-in for admins, legacy authentication blocked, Conditional Access enforced rather than report-only, and a cap on standing Global Administrators.
- **Lifecycle and delegation.** Leavers disabled within 24 hours, groups with owners, helpdesk scoped with Administrative Units.
- **Secure delivery of identity tooling.** Branch protection and review on the repos, security tests in the pipeline, credentials encrypted at rest.
- **Operations.** A restore test in the last 90 days and on-call runbooks for sign-in and sync.
- **AI inside the platform.** Model suggestions in an access review are proposals; a rule blocks any setup where the model's decision is applied without a person.

## Try it (about 3 minutes)

1. Open the live page. A healthy tenant is loaded and checked.
2. Press the guided buttons in order: MFA gap; AI decides, no person; MFA not measured (the review abstains).
3. Edit one number in the JSON box, for example `leaver_disable_hours`, and press "Run the check" to watch the verdict change.
4. On a blocked case, tick "also ask the shared free model". The page labels which model tier answered and whether its answer was verified or rejected.
5. Press "Run the labelled-case eval" for per-class numbers.

## Why it is built this way

- Code decides, the model narrates: the 14 rules are plain data in `spec.json`, and the same input always gives the same verdict.
- Missing measurements produce "needs-info", not a guess.
- The model's explanation is rejected if it cites a rule that did not fail.
- Every sample tenant has a label, and the tests fail if accuracy drops below `baseline.json`.

## Technical details

- C# 12, ASP.NET Core 8 minimal API, plain HTML front end, one container, no database, about 256 MB.
- `Core.cs`: rule operators (lt, le, gt, ge, eq, ne, in, notin), verdict ordering (needs-info, block, review, pass), citation check. `Explain.cs`: client for the shared LLM gateway (`LLM_GATEWAY_URL`, optional). `Evaluate.cs`: labelled-case eval.
- Endpoints: `GET /health`, `/api/config`, `/api/cases`, `/api/rules`, `/api/eval`, `POST /api/check`.
- Rules: 14. Labelled cases: 21 (block 10, review 6, pass 2, needs-info 3).
- Run: `dotnet run --project src/IdentityPosture.Api`. Tests: `dotnet test tests/IdentityPosture.Tests`.
