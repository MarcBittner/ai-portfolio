# instore-screen-pacing-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://instore-screen-pacing-desk-demo.tanglement.dev

![pacing table, avails grid and vendor loop](docs/screenshot.png)

A retailer sells ad time on screens in its stores, but outside vendors own the screens and run the loop. Someone has to say whether a campaign can be sold, tell each vendor what to play, and prove afterwards that it ran. This demo does that for six stores, two screen vendors and one trading day. All data is invented.

## Try it

1. Press **Reset demo day**. The top bar reads *Next: morning* and **Pacing and proof of play** lists three booked campaigns.
2. Under **Avails and booking** press **Check avails**. It reads *900 of 1890 wanted plays are available*: the northern aisles are refused for *exclusivity*, because another coffee brand holds them. Press **Book what fits** and *Ridge Roasters* joins the pacing table.
3. Leave **Screen** on *Harbor Road, entrance*. Press **Take screen offline**, then **Play next daypart**. *Sunfield Juice* shows 192 plays released and 192 make-good, and a note says which screens took them.
4. Press **Play next daypart** twice more. The bar reads *Trading day over*. The screen stayed offline, and nothing is left after the evening to make up its last missed plays, so *Sunfield Juice* shows 192 plays owed.
5. Under **Vendor contract** press **Show delivery intent** to see what Northlight Signage is sent: plays per screen for the chosen daypart.

## Why it is built this way

- The vendor gets a number of plays per screen and daypart, not a play order. The vendor keeps control of its own loop, and the same message works for a second vendor with a different loop.
- Capacity is counted in seconds from each vendor's loop template, so a 10 second and a 15 second spot draw on the same inventory and nothing can be oversold.
- Pacing is a ledger of booked, confirmed, released and make-good plays. A play without proof is never assumed to have run.
- A make-good goes to another zone in the same store first, then the same zone in the same region, and respects category exclusivity. What does not fit is reported as owed.

## Technical details

- TypeScript throughout: Node 22 and Fastify on the server, plain DOM code in the browser, no bundler.
- `src/engine.ts` holds avails, booking, delivery intent, proof of play, pacing and make-goods. `src/app.ts` is the HTTP API with JSON schemas. `GET /api/contract` returns the proof of play schema.
- Vendor API: `GET /vendor/{vendorId}/delivery-intent?daypart=` and `POST /vendor/{vendorId}/proof-of-play`. A repeated `eventId` from the same vendor is counted once.
- Tests (`node:test`) cover capacity limits, exclusivity, make-goods, the booked = confirmed + owed balance, and contract rejections.
- State is in memory: it resets on restart and visitors share it. The vendors are simulated and report every online screen as fully played.
- Not included: sign-in, a database, real screen hardware or playout, forecasting of shopper traffic.

```sh
docker build -t instore-screen-pacing-desk . && docker run -p 8080:8080 instore-screen-pacing-desk
```
