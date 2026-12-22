# slip-charge-replay

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://slip-charge-replay-demo.tanglement.dev

![A rounding clean-up blocked because it moves money on 285 past bookings](docs/screenshot.png)

A marina booking system takes money from boaters, keeps a fee and pays each marina. A change that looks harmless can move a cent on hundreds of bookings. This demo replays a past season through the proposed code, compares every amount with the ledger, and lets the change ship only if it moved what its author said it would. The marinas and bookings are invented.

## Try it

1. Leave **Use one rounding helper for all money** selected and press **Replay last season**. It reads **Blocked**: 285 bookings are under **Changed outside it**, and **Ship it** is greyed out.
2. Look at **Bookings that change**. Every row is a Florida marina, where tax has always been cut off at the cent, not rounded. **Show the Ruby code** shows how the clean-up lost that rule.
3. Press **Draft note to the author** for a short explanation of the block.
4. Press **Treat European prices as VAT included**, then **Replay last season**. It is blocked again: the code also reached the Canadian marina.
5. Press **VAT included, second attempt**, then **Replay last season**. It reads **Passed**. Press **Ship it** and the **Release log** shows it as shipped.

## Why it is built this way

- The ledger is the specification. An old system has rules nobody wrote down, and past charges are the one record that holds all of them.
- Each change declares which bookings and which amounts it may move. A review then argues about one sentence instead of a whole diff.
- Code decides the verdict. It also checks that every booking still balances: boater payment equals platform fee plus marina payout. The API refuses to ship a blocked run.
- A language model only words the note to the author. A note that states a number the replay did not measure, or calls a blocked change safe, is replaced by a fixed template.

## Technical details

- Ruby 3.3 and Rails 8.1 (API only), PostgreSQL through Active Record. Money is held as integers in the currency's smallest unit, and currencies are never added together.
- React 18 and TypeScript, built with Vite.
- The five proposed changes are Ruby classes in `app/money/changes/`, written for this demo. The screen shows the same files the replay runs.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: Minitest against a real PostgreSQL (today's code reproduces the ledger exactly, each change gets the expected verdict, a blocked run cannot ship) and Vitest for money formatting.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, uploading your own change, refunds, currency conversion.

```sh
docker build -t slip-charge-replay . && docker run -p 8080:8080 slip-charge-replay
```
