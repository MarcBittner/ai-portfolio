# lending-platform-change-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://lending-platform-change-desk-demo.tanglement.dev

![change desk screen](docs/screenshot.png)

The person who runs a microfinance lending platform has to keep repayments working, change the cloud setup without losing data, and keep each lender's records private. This desk shows one case of each: a month-end failure and its cause, a risky infrastructure change that gets stopped, and a fixed hole that let one lender read another's loan. All lenders, borrowers and figures are invented.

## Try it

1. Press **Replay the spike**. You see *Repayments are failing or waiting*: 200 database connections wanted, 90 free, 880 repayments failing per second.
2. Press **Apply the fix**. **Pool size per instance** becomes 4 and the result turns to *Repayments go through*.
3. Press **Review change**. The loaded change reads *BLOCKED: do not apply*, with the database replacement, the open firewall rule and the connection shortfall listed.
4. Press **Load the corrected change**, then **Review change**. It reads *SAFE TO APPLY*.
5. Leave **Signed in as** on Amara and **Loan number** on LN-2001 and press **Open loan**. Before the fix the answer is 200 with another lender's borrower. After the fix it is 404.

## Why it is built this way

- The incident and the change review use the same connection arithmetic, so the outage you replay is one the review would have stopped.
- The review reads the JSON that `pulumi preview --json` prints, so it can sit in a pipeline before `pulumi up` and fail the build.
- The access fix is in the data lookup, not the screen: a loan from another lender is never loaded. It answers 404 so loan numbers cannot be probed.
- Resources that do not change are still checked for connections, because adding instances can break a database the change never touches.

## Technical details

- Java 21 and Spring Boot 3.5, one service that also serves the page. No database: the loan book is held in memory.
- `infra/` is a Pulumi program in TypeScript for Cloud Run, Cloud SQL, Cloud Storage and GKE. CI typechecks it. It has not been applied to a cloud account.
- `bitbucket-pipelines.yml` shows where the review runs: `java -jar app.jar review preview.json` exits 1 when a change is blocked. The pipeline file has not been run.
- The incident is a model: it assumes 80 requests per instance, 25 ms per query and 10 connections held back. It is not a load test.
- Tests (JUnit) cover the connection arithmetic, the blocked and safe changes, the access fix and bad input.
- Not included: sign-in (the officer is chosen on the page), a real database, a real cloud deployment from this code. The old endpoint is left in on purpose to show the fault and returns invented data only.

```sh
docker build -t lending-platform-change-desk . && docker run -p 8080:8080 lending-platform-change-desk
```
