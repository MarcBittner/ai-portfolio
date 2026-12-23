# agreement-renewal-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://agreement-renewal-desk-demo.tanglement.dev

![renewal territory screen](docs/screenshot.png)

A software seller has a territory of customers on separate contracts. Some renew soon and use less than half of what they bought. This desk ranks the accounts, says what to do next for each, prices one Enterprise Agreement in place of several contracts, drafts the notes for the executive meeting and shows how far the quarter forecast is from target. All customers and figures are invented.

## Try it

1. Press **Reset sample data**. **Harbor Regional Health** is first, tagged **Rescue renewal**, and $382,000 shows as at risk.
2. Click **Harbor Regional Health**, then press **Record a rollout wave** three times. The tag becomes **Renew** and the amount at risk falls to $0.
3. Click **Keystone County Schools**. Three suites end on three different dates, so the advice is one agreement.
4. Set **Term** to **5 years**. You see the yearly and total price with a single end date, and below it the meeting brief for the CTO.
5. Set **Pipeline stage** to **Propose**. **Weighted forecast** rises from $327,100 to $447,900 and the gap shrinks.

## Why it is built this way

- The next step for each account comes from fixed rules on usage, renewal date and number of contracts, so a seller can explain every ranking.
- Usage is weighted by contract value. A large idle contract counts for more than a small one.
- The forecast weights each deal by its stage and shows committed money separately, so early deals do not look closed.
- The meeting brief is filled from the account's own numbers. No language model writes it, so it cannot state a figure the account does not have.

## Technical details

- Python 3.11 and FastAPI (API docs at `/docs`), one static HTML page with plain JavaScript.
- Data is held in memory, shared by all visitors and reset on restart.
- Term discounts (8% for 3 years, 12% for 5) and stage weights are assumptions, not any vendor's price list.
- Tests: pytest for the rules and the API, run in CI.
- Not included: sign-in, CRM import, saved history.

```sh
docker build -t agreement-renewal-desk . && docker run -p 8080:8080 agreement-renewal-desk
```
