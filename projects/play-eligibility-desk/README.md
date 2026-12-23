# play-eligibility-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://play-eligibility-desk-demo.tanglement.dev

![a bet refused because the customer excluded themselves](docs/screenshot.png)

A sportsbook has to decide on every bet whether this customer may play right now: verified identity, safe login, a licensed location, no self-exclusion, not a prohibited person, and inside their loss limit. This demo makes that decision, shows each reason, and refuses to guess when an outside vendor does not answer. All customers, rules and vendors are invented.

## Try it

The first load can take a minute if the app has been idle.

1. Press **Reset sample data**, click account **A-1002**, then press **Check bet**. It reads **ALLOWED** and **Room left** drops from $30.00 to $5.00.
2. Press **Send same request again**. The stored answer comes back and nothing is reserved twice.
3. Press **Check bet** again, which is a new request. It reads **BLOCKED** on **Within weekly loss limit**.
4. Click **A-1001**, set **Vendor condition** to **Location vendor times out once** and press **Check bet**: the answer arrives on try 2. Choose **Location vendor is down** and press it again: **HELD**.
5. Press **Self-exclude customer**, set **All vendors healthy** and press **Check bet**. It reads **BLOCKED**, and **account.self_excluded** is in the events table.

## Why it is built this way

- A missing vendor answer holds the bet. A known failure still shows as blocked, so an outage cannot hide a self-exclusion.
- Each request carries a key. A retry gets the first answer back, so a lost response never reserves a stake twice.
- The account row is locked while the limit is checked, so parallel bets cannot pass it together. Vendors are called before the lock, so a slow one does not stall the account.
- Each decision and its event are written in one transaction, so another service never misses one or hears of one that did not happen.

## Technical details

- Java 21, Spring Boot 3.3, REST API, PostgreSQL through `JdbcClient`. The page is plain HTML and JavaScript.
- `Rules.java` holds the checks, `Providers.java` the vendor timeout (250 ms) and three tries, `PlayService.java` the transaction and the outbox table.
- One Docker image that starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- JUnit tests run in CI against a real PostgreSQL: rules, repeated keys, retry and hold, eight parallel bets, self-exclusion.
- Not included: sign-in, real vendors, a message broker to drain the outbox, real state regulations.

```sh
docker build -t play-eligibility-desk . && docker run -p 8080:8080 play-eligibility-desk
```
