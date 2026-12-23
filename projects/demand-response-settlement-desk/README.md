# demand-response-settlement-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://demand-response-settlement-desk-demo.tanglement.dev

![settlement screen with one held site and one disputed statement line](docs/screenshot.png)

A company that pools customers' batteries, generators and flexible loads gets paid when they help the power grid. It has to register each site, say how much it can deliver, and then work out what each customer is owed. This desk does those three jobs and shows where the money does not add up. The companies, meters and prices are invented, and the market rules are simplified.

## Try it

1. Press **Reset sample data**. On **1. Enrollment**, find **Standby generator B** and press **Check** under *PJM capacity (emergency)*. It is blocked because there is no emergency run permit.
2. Press **Record permit**, then **Submit registration**. The market system times out. Press **Submit registration** again: the site is accepted once, with one reference.
3. Open **2. Availability** and press **Add outage** (the form already holds 200 kW on the yard battery). A 170 kW shortfall appears and the market's figure is marked out of date. Press **Send declaration**.
4. Open **3. Settlement** and press **Calculate settlement**. One site matches the market statement, one is held for a missing meter reading, and one differs by $13.79 with the reason.
5. Press **Load readings**, then **Calculate settlement** again: the held site settles. Press **Trace** on the extrusion line to see the baseline days and each money line.

## Why it is built this way

- Program rules (minimum size, notice, meter interval, baseline days, prices) are database rows, so a rule change does not need new code.
- A missing meter reading holds that site's payment. Estimating it would pay money on data nobody recorded.
- Each market request carries a key built from the site and program, so retrying after a timeout cannot register a site twice.
- Every settlement run is added, never edited, and stores a fingerprint of the readings and rules it used.

## Technical details

- C# and ASP.NET Core 8 minimal API, PostgreSQL 15 through Npgsql with parameterised SQL, plain JavaScript front end.
- The calculation is a pure function (`Domain.cs`): a "high 4 of 5" baseline, delivered kW, energy, capacity, penalty and the customer's share.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: xUnit for the baseline, money, eligibility and CSV rules, and API tests against a real PostgreSQL, both run in CI.
- The market operator is simulated inside the app. There is one past event and one declaration day.
- Not included: sign-in, real operator or utility connections, XML or SOAP messages, scheduled imports, outage editing.

```sh
docker build -t demand-response-settlement-desk . && docker run -p 8080:8080 demand-response-settlement-desk
```
