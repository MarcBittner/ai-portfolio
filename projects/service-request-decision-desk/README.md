# service-request-decision-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://service-request-decision-desk-demo.tanglement.dev

![request queue and one request under review](docs/screenshot.png)

A care program for older adults has to answer each request for a service, such as more home care hours, within 3 days. The answer waits on reviews by several people, and the participant is owed a plain letter. This desk shows what is due, holds the decision until the reviews are in, drafts the letter, and checks a rewrite of the old due date screen against what that screen used to say. All people and data are invented.

## Try it

1. Press **Reset sample data**. The **Request queue** lists five requests with the most urgent first.
2. Click **Rosa Medina · Home care hours**. **Approve** and **Deny** are disabled until **Sign Social work review** is pressed.
3. Press **Sign Social work review**, type a reason in **Reason (needed to deny or extend)**, and press **Deny**.
4. Press **Draft participant letter with AI**. A letter appears with a line saying who wrote it and whether it passed the checks. Press **Approve letter**. Nothing is sent.
5. Press **Rewrite check**. It lists 14 past requests and marks the ones the old page dated later than the deadline.

## Why it is built this way

- The rules live in the C# service, so a decision cannot skip a review even if the screen is wrong. The disabled buttons are only a convenience.
- The old date logic is ported line for line and run beside the new rule. A rewrite should show where behaviour changes, and here it changes for any request that spans a weekend.
- The model never receives the participant's name. It writes a placeholder, and the server fills it in afterwards.
- Code checks each draft for the decision, the service, the right to appeal, diagnosis codes and invented phone numbers. A failed draft or a missing model gives the standard template, and a person still has to approve it.

## Technical details

- C# on .NET 8, ASP.NET Core minimal API, SQLite (in memory) through Microsoft.Data.Sqlite.
- React 18 and TypeScript, built with Vite and served by the same service.
- The old Web Forms code-behind is in `legacy/` for reference.
- Tests: NUnit for the date rules, review rules, letter checks and the API; Vitest for the clock wording.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- The deadline is modelled on the PACE service determination timeframe (42 CFR 460.121) and is a simplification.
- Not included: sign-in, real participant records, HIPAA controls. Data resets on restart and visitors share it.

```sh
docker build -t service-request-decision-desk . && docker run -p 8080:8080 service-request-decision-desk
```
