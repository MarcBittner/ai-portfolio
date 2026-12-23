# resale-upgrade-checkout

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://resale-upgrade-checkout-demo.tanglement.dev

![the marketplace listing, the money and seat checks, and an order that timed out and was then confirmed](docs/screenshot.png)

A ticket marketplace sells seats it does not fully control: partners resell them, fans resell them, and fans want to move to better ones. When a partner is slow or a card fails, a seat can be sold twice or a fan can pay and get nothing. This demo sells seats for one show, lets you cause those failures and shows how each one ends. All events, partners and money are invented.

## Try it

1. In **What goes wrong** pick **Partner times out, but did book**, then press **Buy** on seat 115-G-4. The order shows **pending**: the money is authorized, not taken, and the seat stays held.
2. Under **Order timeline** press **Reconcile with partner**. The order turns **confirmed** and the money is taken once.
3. Open **Upgrade my seat**, pick **Everything works**, tick **Fan double-clicks** and press **Upgrade** on 101-D-7. You pay the $145.00 difference, one order is created and your old seat 226-K-12 goes back on sale.
4. Untick **Fan double-clicks**, pick **Card is declined** and press **Upgrade** on seat FLR-C-11. The order is **declined** and you keep 101-D-7.
5. Open **On-sale rush** and press **Run on-sale**: 500 fans, 40 seats, 40 tickets, none sold twice. Untick **Hold the seat before charging** and run it again to see the same seats sold many times over.

**Start over** resets your copy of the show. Each browser tab has its own.

## Why it is built this way

- **Hold, authorize, confirm, then capture.** Money is only taken after the seller has confirmed the seat, so most failures end with nothing to refund.
- **A timeout is its own state.** Silence from a partner does not mean no. The order stays open until the partner is asked again, then it is captured or voided.
- **One listing per physical seat.** Each feed has its own format, so each gets an adapter. Stale and unreadable records are kept off sale and listed with the reason.
- **Upgrades come from unsold stock.** Unsold box-office seats in a better area become offers, priced by demand and time to the show, so an event needs no setup.

## Technical details

- C# on .NET 8 (ASP.NET Core minimal API). React 18 and TypeScript, built with Vite.
- Partner feeds, partner booking and the card processor are stand-ins inside the app, driven by the failure you pick.
- One lock covers check-and-hold for a show. A repeated idempotency key returns the first result.
- State is in memory. It resets when the app restarts.
- Tests: xUnit covers the feed merge, checkout and upgrade outcomes, the rush and the HTTP API. Vitest covers the display helpers. Both run in CI.
- Not included: sign-in, a database, real payments, more than one server (which would need the hold in shared storage).

```sh
docker build -t resale-upgrade-checkout . && docker run -p 127.0.0.1:8080:8080 resale-upgrade-checkout
```
