# AI-DLC delivery and defect-triage desk

An engineering manager's weekly check of one team that builds software for EMS and hospital data: is AI-assisted development under human oversight, are delivery and quality measured with customer defects triaged fast, and is the cloud release secure for patient data. Built in C# on ASP.NET Core.

**Live demo:** https://ai-dlc-defect-triage-delivery-desk.demo.tanglement.ai (all data is made up)

## What it shows

- **AI-driven development with human oversight.** AI-written code and AI-written tests need a named human reviewer and validation, risky record paths need a second reviewer, and patient data never goes into a prompt. A team that skips this is blocked.
- **Delivery, quality and reliability metrics with defect triage.** Change failure rate, lead time, sprint commitments met, escaped defects, reopen rate, how quickly a severity-1 customer report is acknowledged and how many customer-reported defects are triaged within two days.
- **Secure, scalable cloud delivery for health data.** Encryption, agency-to-agency isolation tests, an audit log of record access, a rehearsed rollback and no open critical vulnerabilities.

## Try it (about 3 minutes)

1. Open the live page. A healthy team is loaded and checked.
2. Press the guided buttons in order: AI code, no human review; Severity-1 defect acknowledged late; Patient data not encrypted; No change-failure data (the check abstains).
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
- Rules: 16. Labelled cases: 22 (block, review, pass, needs-info).
- Run: `dotnet run --project src/DeliveryDesk.Api`. Tests: `dotnet test tests/DeliveryDesk.Tests`.
