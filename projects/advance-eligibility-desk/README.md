# advance-eligibility-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://advance-eligibility-desk-demo.tanglement.dev

![support inbox with a declined member](docs/screenshot.png)

A money app offers small cash advances before payday. Members who are turned down write to support asking why, and the team wants to approve more of them without more late repayments. This page finds the paycheck in the bank deposits, shows each check behind a decision, writes the reply, and tries a new rule before it ships. All members, deposits and repayment history are invented.

## Try it

1. The **Support inbox** opens on member **M-1002**, who is **Declined**: only two paychecks have arrived.
2. Press **Connect payroll**. The decision becomes **Approved for $125** and the reply to the member is rewritten. Press **Send $125**; the button changes to **$125 sent**.
3. Click **M-1005**, whose direct deposit moved to another bank. Press **Connect payroll**: the payroll provider times out and nothing changes. Press it again and the member is approved.
4. Press **Test a rule change**, then **Run test**. It lowers the income minimum to $1,100 and says **Keep testing**: more members are approved, but a rise in late repayment cannot be ruled out yet.
5. Press **Reset data** to start over.

## Why it is built this way

- Pay is a deposit that repeats on a schedule, not the biggest or latest one. Transfers between a person's own accounts do not count, and swinging pay counts at its lower quarter.
- Every decision is a list of checks with the measured value and the value needed, so support can answer without asking an engineer.
- A unique index allows one open advance per member, so a double click or a retry cannot send money twice.
- A new rule is shown two ways: replayed on everyone, and split 50/50 with a 95% range, so a difference that could be chance is not called a win.

## Technical details

- Java 21, Spring Boot REST API, PostgreSQL 16 through JDBC with Flyway migrations.
- React 18 and TypeScript, built with Vite.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: JUnit for the income and decision rules and for the API against a real PostgreSQL, Vitest for the number formatting. CI runs both.
- The payroll provider is a stand-in behind a one-method interface.
- The split test is computed from invented history. It assigns members by a hash of their ID; it does not collect live results.
- Not included: sign-in, real bank or payroll connections, moving money.

```sh
docker build -t advance-eligibility-desk . && docker run -p 8080:8080 advance-eligibility-desk
```
