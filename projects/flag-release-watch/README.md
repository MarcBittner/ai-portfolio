# flag-release-watch

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://flag-release-watch-demo.tanglement.dev

![three feature flags, one marked broken](docs/screenshot.png)

A developer switches a new feature on for some users and wants two answers at once: did I just break anything, and is anyone using it? This demo answers both for three features of an online shop, and shows that switching one off reaches every running app. The shop, its users and its traffic are invented.

## Try it

1. Press **Reset demo**. **New checkout page** reads **Broken**: about 7% of users who have it hit an error, against 1% without. **One-tap reorder button** is healthy, but under 2% of the people who see it use it.
2. On **New checkout page**, press **Turn off**. Under **Did every app get the change?** the new row reads **40 of 40** received. The red error line on the card stops.
3. Press **Cut 10 clients off for 6 seconds**, then straight away press **Turn on**. The new row reads **30 of 40**. A few seconds later it reads **40 of 40**, with 10 under **Caught up after reconnect**.
4. Under **The SQL behind those numbers**, set **Warehouse** to **BigQuery**. The same query is rewritten with `SAFE_DIVIDE`, `COUNTIF` and `APPROX_QUANTILES`.
5. Press **Run SQL checks**. Six lines read **Pass**.

Tick **Turn off broken flags automatically** and a broken flag is switched off for you. All visitors share one shop.

## Why it is built this way

- A flag is called broken only when users with it fail clearly more often than users without it: at least 100 of each, a two-proportion test, and a gap of more than 2 points. The screen re-tests every second, so a looser rule would raise false alarms.
- One query builder writes the SQL for seven engines. Each engine states how it divides, counts with a condition, finds a percentile and rounds a time bucket, because these are where the same query silently gives different answers.
- Flag changes are numbered and sent over server-sent events. A client that reconnects says the last number it saw and gets only what it missed. If the server cannot prove it has all of it, it sends the full set.
- Each simulated visit is decided by one client's own copy of the flags, so a client that missed a change really does keep serving the old feature until it catches up.

## Technical details

- TypeScript on both sides. Node 22 server with no framework, React 18 built with Vite.
- Events go into the SQLite built into Node, held in memory and kept for two minutes.
- Tests (`node --test`): the same conformance checks on SQLite and on a real Postgres, the generated SQL for every dialect, replay after a dropped connection over a real socket, the verdict rule and the HTTP API.
- The BigQuery, Snowflake, PrestoDB, ClickHouse and MySQL queries are generated and tested as text. They have not been run against those engines.
- Not included: sign-in, a durable event pipeline, more than one server, delivery across regions. The delivery times shown are inside one process.

```sh
docker build -t flag-release-watch . && docker run -p 8080:8080 flag-release-watch
```
