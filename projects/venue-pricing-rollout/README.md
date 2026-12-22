# venue-pricing-rollout

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://venue-pricing-rollout-demo.tanglement.dev

![go-live checks and new prices for a yoga studio](docs/screenshot.png)

A yoga studio or an event hall wants prices that follow demand, but its booking system, its marketing offers and its house rules were never built for that. This demo connects a pricing rule to each business's own booking export, checks that nothing breaks, and only then writes the new prices back. Both businesses and all bookings are invented.

## Try it

1. Press **Reset sample data**, then **Dry run**. *Juniper Yoga Studio* shows *1 of 5 checks pass*: prices are read 100 times too high, and cancellations, a private hold and an advertised offer are mishandled.
2. Set **Price is stored in** to *cents*, **Cancelled bookings** to *free the place*, **Private holds** to *leave alone* and **Marketing offers** to *keep the offer price*. Press **Dry run**: all 5 pass and a table of new prices appears.
3. Press **Go live**, then **Go live** again. The first writes 10 prices; the second writes 0.
4. Press **Save as playbook**, choose **Foundry Event Hall**, press **Apply playbook**, then **Dry run**. Only one check fails: the hall's price column is the deposit, not the public rate.
5. Set **Price column** to *ListRate* and **Price is stored in** to *dollars*. Press **Dry run**, **Go live** and then **Roll back** to restore the old prices.

## Why it is built this way

- Nothing is written until every check passes on a dry run, and changing a setting throws the earlier result away.
- Each booking system keeps its own column names and units. Only the choices that are about the business carry over in the playbook.
- Prices are written back in the unit the booking system already uses, and a second run writes nothing, so a retry is safe.
- The pricing rule is deliberately plain: how full the same weekday and time ran in past weeks, at most 20% per run, inside the owner's floor and ceiling. Every price shows its reason.

## Technical details

- TypeScript end to end: a Node HTTP server with no framework, and a React 18 screen built with Vite.
- `src/connector.ts` turns each export into one slot shape, `src/engine.ts` prices it, `src/rollout.ts` holds the checks, go-live, roll back and playbook.
- State is in memory, shared by visitors, and reset on restart.
- Tests (Vitest) cover the failing first draft, the price limits, the single write and roll back, the playbook, and the HTTP errors.
- Not included: a real booking system or pricing service, sign-in, bookings arriving during a rollout.

```sh
docker build -t venue-pricing-rollout . && docker run -p 8080:8080 venue-pricing-rollout
```
