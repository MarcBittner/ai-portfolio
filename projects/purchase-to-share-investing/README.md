# purchase-to-share-investing

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://purchase-to-share-investing-demo.tanglement.dev

The live site sleeps when idle, so the first visit can take about a minute.

![phone screen with shares bought from card purchases, beside the server steps](docs/screenshot.png)

Some investing apps buy you a little stock in the shops you pay. People trust that only if each purchase buys exactly once, even when the bank repeats itself or the broker goes quiet. This demo shows the phone screen a customer sees next to what the server does about each of those problems. The shops, shares and money are invented.

## Try it

1. Press **Bluebird Coffee $6.40**. A new line appears on the phone, marked **Invested**, and **Your shares** goes up by $1.00.
2. Press **Send last purchase again**, then **Send a forged purchase**. The first shows **Duplicate** under *What the server did*. The second shows **Bad signature. Nothing was saved**. Nothing new is bought.
3. Press **Reply lost**, then **Streamly monthly $15.49**. The books differ for a few seconds, then match again with one order, not two.
4. Press **Broker down**, then **Northmart $82.37**. After three tries (about 8 seconds) it appears under **Needs a person**. Press **Broker up**, then **Replay**.
5. Press **Broker up** if it is not selected, then **Fuel station $42.10**. The card statement spells the shop oddly, so press **It is Motorline Fuel**. Press the fuel button again and it is matched by itself.

**Auto-invest rules** on the phone sets the amount per shop, pauses a shop and caps the month. **Start over** gives you a fresh account.

## Why it is built this way

- Each bank transaction id is stored once and each broker order carries an id made from the purchase. A repeat or a retry finds what is already there, so money cannot move twice.
- The webhook only queues the purchase and a worker does the buying. A slow or broken broker delays a buy without losing the purchase, and after three tries a person sees it.
- Holdings are added up from the ledger and never stored as a running total, and the ledger is compared with the broker's orders on every screen refresh.
- Unknown shop names are asked about, not guessed. Buying the wrong company's stock is worse than waiting.

## Technical details

- TypeScript throughout. Express 5 REST API on MongoDB with the official driver.
- The screens are React Native components, run in the browser through React Native for Web. They have not been built for iOS or Android.
- The queue (visibility timeout, retry limit, dead-letter state) and the purchase steps are kept in MongoDB. They stand in for a managed queue and workflow service; no cloud services are used.
- Card events are signed with HMAC-SHA256. Each visitor gets an account and a signed token, and can only read their own records. Data is deleted after six hours.
- Tests run against a real MongoDB and cover name matching, duplicates, forged and malformed events, access between accounts, retry and replay, a lost broker reply, rules and the monthly limit.
- Not included: a real bank or broker, live prices, selling, identity checks, password sign-in.

```sh
docker build -t purchase-to-share-investing . && docker run -p 8080:8080 purchase-to-share-investing
```
