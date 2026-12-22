# claim-intake-reserve-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://claim-intake-reserve-desk-demo.tanglement.dev

![loss reports held for a person, above the claim and reserve totals](docs/screenshot.png)

A third-party claims administrator receives loss reports by web form, email and phone, and someone retypes each one, checks the policy, sets a reserve and picks an adjuster. This app does that work when the report is clean, and hands it to a person with the reason when it is not. It then stops any payment that goes past the reserve or past the requester's authority. Every policy, person and report is invented.

## Try it

1. Press **Process 12 new loss reports**. **Claims opened** shows 8 and **Need a person** shows 4, each with its reason.
2. In the first held report change `HO-10321` to `HO-10488` and press **Run intake again**. It opens a claim.
3. Under **Claims** press **CLM-00001**, then **Request payment**. $12,000 is above the adjuster's authority, so it reads **Awaiting approval**.
4. Press **Approve**: you cannot approve your own request. Set **Acting as** to **Ray Obuya (supervisor)** and press **Approve**. It reads **Issued**.
5. Press **Request payment** again. It is refused because only $5,400.00 is left in the reserve.

## Why it is built this way

- Nothing is guessed. A missing policy number, an unreadable amount, a lapsed term, an excluded cause or a likely duplicate holds the report, because a wrong claim costs more than a slow one.
- Money rules run on the server, under a lock on the claim row, so two requests at once cannot overdraw the reserve. Pending payments count against it.
- Each payment request carries a key with a unique index, so a double click or a retried call pays once.
- The board loads in a fixed number of queries. A test fails if the count grows with the number of claims.

## Technical details

- Ruby on Rails 8.1 JSON API, SQLite, money stored as integer cents.
- React 18 and TypeScript, built with Vite and served by Rails.
- Services: `LossReportReader` (reads `Label: value` lines), `Intake` (coverage, duplicate, reserve, adjuster by state licence and load, diaries), `PaymentsDesk` (authority and reserve limits).
- Tests: Minitest for intake, payments and the query count, Vitest for display helpers, and a Brakeman security scan. All run in CI.
- Not included: sign-in (you choose who you are acting as), free-form report text without labels, document upload, sending mail or money. Data resets on restart and visitors share it.

```sh
docker build -t claim-intake-reserve-desk . && docker run -p 8080:8080 claim-intake-reserve-desk
```
