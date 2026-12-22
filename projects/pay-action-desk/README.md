# pay-action-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pay-action-desk-demo.tanglement.dev

![queue of pay actions with one open for approval](docs/screenshot.png)

A personnel office handles changes that move someone's pay: a promotion, a new housing allowance, a special duty. If the order is missing, or one person both enters and approves the change, or the back pay is worked out by hand, somebody gets paid wrongly. This desk blocks the first two, calculates the third, and posts approved changes to the pay run once. All people and figures are invented.

## Try it

1. Press **Reset sample data**. You start as **Clerk**. Open **PA-1003**: **Submit for approval** is disabled and the screen says to attach the promotion order.
2. Press **Attach document**, then **Submit for approval**. The status reads *Waiting on approval*.
3. Press **Approver**. The panel shows the back pay days and the amount due. Press **Approve**.
4. Open **PA-1004**. **Approve** is disabled, because this approver submitted it.
5. Press **Payroll**, then **Run pay**. A message says how many actions were posted and the total. Press **Run pay** again: it says the period was already run and nothing was paid twice.

## Why it is built this way

- The API enforces roles, the document rule and the two-person rule. A disabled button only explains why.
- Each change carries a version number. An approval made from an out-of-date screen is refused instead of overwriting newer work.
- The pay run claims its period with a database key inside the same transaction that posts the money. A second click cannot pay again, and a failed run leaves the period open.
- Money is held in whole cents and every month counts as 30 days, so back pay can be checked by hand.

## Technical details

- Angular 20 with standalone components and signals. The table, status badge, summary card, pay impact panel and money pipe in `web/src/app/ui` are reusable.
- Node.js 22 REST API. The handler in `src/api.js` takes an API Gateway style event, so it can run as an AWS Lambda function. It has not been deployed to AWS; `src/server.js` calls it here.
- PostgreSQL 15 through `pg` with parameterised SQL. The container starts its own database, or uses `DATABASE_URL` when set.
- Sign-in is a demo: picking a role returns a signed one-hour token. A real system would take identity from a provider such as Okta.
- Tests (`node --test`, against a real PostgreSQL) cover the back pay arithmetic, token checks, the document and two-person rules, stale updates, the pay run and input validation. CI also builds the Angular app.
- Not included: real sign-in, schema migrations, file upload (attaching records that the document exists), browser tests. Data resets on restart and visitors share it.

```sh
docker build -t pay-action-desk . && docker run -p 8080:8080 pay-action-desk
```
