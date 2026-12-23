# retirement-scenario-record-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://retirement-scenario-record-check-demo.tanglement.dev

![three retirement scenarios side by side](docs/screenshot.png)

A federal employee about to retire has two questions: what will I get if I leave on this date, and is my record right? This planner compares three dates side by side, lists what is missing or inconsistent in the record, shows what each item is worth each month, and holds back filing until those items are closed. All employees and figures are invented.

## Try it

The page may take a minute to wake on the first visit.

1. Press **Reset sample data**. **Employee** shows *100417 · Claims examiner · FERS*. **Scenario A** is reduced 25% for age, and all three **Prepare filing** buttons are off.
2. Under **2. Check your record**, press **I have the Deposit paid receipt and DD-214**. All three amounts rise. Scenario A loses its reduction and gains a payment until age 62.
3. Press **I have the Earnings and leave statement**. The amounts rise again and the filing buttons turn on.
4. In **Scenario C**, set **Survivor benefit** to *Full*, then press **Prepare filing with C**. A box reads **Ready to file SF 3107** and names the documents to attach. Nothing is sent.
5. Choose *100902 · Records supervisor · CSRS* in **Employee**. Its record has a break of several years, with the monthly amount it would add.

## Why it is built this way

- Each item in the record has a dollar figure, worked out by calculating the annuity with and without it, so the employee knows which document to chase first.
- The old system's fixed-width record is read by one parser that rejects a bad line by number, and the page shows the raw record next to what was read from it.
- The server refuses to prepare a filing while an item is open. The disabled button is only a convenience.
- Every amount comes with the steps that produced it, because a retirement figure nobody can check is not much use.

## Technical details

- C# on .NET 8 (ASP.NET Core minimal API), PostgreSQL through Npgsql with parameterised SQL.
- React 18 and TypeScript built with Vite, styled with the U.S. Web Design System.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Visitors share the data, and it resets on restart.
- Tests: xUnit for the annuity rules, the record parser, the record check and the API against a real PostgreSQL; React Testing Library with an axe accessibility check for the page. Both run in CI.
- The rules are a simplified form of the published CSRS and FERS rules. Not included: sign-in, early or disability retirement, part-time service, future pay raises, cost-of-living adjustments, taxes and insurance premiums, and a manual screen reader audit.

```sh
docker build -t retirement-planner . && docker run -p 8080:8080 retirement-planner
```
