# storefront-sync-checkout-ledger

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://storefront-sync-checkout-ledger-demo.tanglement.dev

![shopper app beside the money check, orders and catalog sync](docs/screenshot.png)

A marketplace sells what many brands keep in their own online stores, so prices and stock change under it, payment replies get lost and shoppers return things. This demo has a shopper app and a back office on one API, and shows the catalog, the card provider and the store credit staying correct through each of those. All brands, shoppers and money are invented.

## Try it

1. Press **Reset sample data**. Press **Add** twice on **Stoneware mug**, set **Payment network** to **Charges, then the reply is lost** and press **Pay**. The order is `unknown` and **Money check** shows the provider holding $34.00 more than the ledger.
2. Press **Pay** again: it is the same payment, so nothing new is charged. Press **Reconcile**: the order becomes `paid` and the two totals agree.
3. Press **Refund 1** on that order. $22.00 goes back to the card and the 5% reward earned on that mug is taken back.
4. Press **Clear cart**, set **Payment network** to **Works** and add the sand **Canvas tote**. Press **Brands change their stores**, then **Sync catalog**: a new option appears, a candle sells out, a late update is ignored and a zero price is refused. Press **Pay**: the price changed, so nothing is charged.
5. Press **Two shoppers buy the last one**. One order is paid and the other is told there is none left.

## Why it is built this way

- The database holds the rules: prices above zero, stock and credit never negative, one order per payment key, and ledger entries that add to zero and cannot be edited. A code path that forgets a check still cannot break them.
- The payment provider is called outside the database transaction. Stock and credit are held first, so a lost reply leaves an `unknown` order to reconcile, not a guess.
- Sync applies each brand update by version number inside its own savepoint. A late or bad row does not undo the good ones, and units held by unfinished orders are not put back on sale.
- Reward credit that was already spent comes off a refund, so a balance never goes below zero.

## Technical details

- TypeScript throughout: Node 22 HTTP API, React 18 web front end with a phone-width shopper view, PostgreSQL 15 with `pg` and hand-written SQL.
- Schema, constraints, triggers and indexes are one migration file in `migrations/`, applied at start.
- Tests run against a real PostgreSQL in CI: split payment, repeated and concurrent payment keys, last-unit race, lost and declined payments, partial refunds, spent reward, ledger rules, catalog sync and the HTTP API.
- One Docker image with its own PostgreSQL, or `DATABASE_URL` for an external one. Data resets on restart and visitors share it.
- Not included: a real payment provider or brand store (both are simulated in database tables), sign-in, a native iOS app, search, recommendations, ads.

```sh
docker build -t storefront-sync . && docker run -p 8080:8080 storefront-sync
```
