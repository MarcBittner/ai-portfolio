# Shared stock push planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-stock-push-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)

A seller has one stock count and lists it in a shop and on marketplaces. In a sale, a marketplace takes only a few stock updates a minute, and kits use the same parts as single items. Numbers come late, and customers buy units that are gone. This planner picks which updates go first and how much each listing should hold back.

**Live demo: [shared-stock-push-planner-demo.tanglement.dev](https://shared-stock-push-planner-demo.tanglement.dev)**

The shop, its stock and its buyers are invented.

![Three rules compared 16 minutes into a sale, and the next updates for each channel](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-stock-push-planner/docs/screenshot.png)

## Try it

1. Read the table. The sale is 16 minutes old and the three rules met the same buyers. The planner has cancelled no order, a flat reserve one, and showing full stock three.
2. Set **Channel that refuses updates, 14:10 to 14:25** to Marketplace and press **Run to 15:00**. The planner ends with 163 shipped and 3 cancelled. The flat reserve cancels 6, full stock 18.
3. Look at **Orders that had to be cancelled so far**. Each one names when its listing was last updated.
4. Set **One cancelled order costs as much as** to 1. The planner now takes more risk: 167 shipped and 9 cancelled. Set it back to 5.
5. Set the channel back to None and press **Play 100 hours**. The planner scores 159.1 on average, the flat reserve 146.3. It loses 4 of the 100 hours to the flat reserve.

## What it does

| Part | What it does |
|---|---|
| This planner | Shipped and cancelled orders beside two common rules |
| What if | An outage, the cost of a cancelled order, a flat reserve, more buyers than expected |
| Updates to send now | The next updates for each channel, with the number, the risk and the reason |
| Orders that had to be cancelled so far | What went wrong under each rule, and when that listing was last updated |
| Was this hour just lucky? | The averages of 100 hours with different buyers |
| Use your own numbers | Four CSV tables: stock, products, channels and listings |

## Why it is built this way

- **The reserve follows the wait.** A listing holds back what the other listings are likely to sell from the same part before its number can be replaced. A slow channel holds back more than a fast one. This relies on the sales pace in your table.
- **The cost of a cancelled order sets the risk.** At 5 to 1, a unit is shown when the chance to ship it is at least 5 in 6. At 1 to 1, half is enough. Each order counts the same, so margins are not weighed.
- **The riskiest number goes first.** Each update is scored by the orders it may save before the next chance. A listing that sells and shows too much beats one that changed earlier.
- **The last units go to one place.** The channel that can be corrected soonest is planned first, and the others count on what it will show. Without this, two sold-out channels would both offer the same last unit.
- **The comparison is fair, but it is a simulation.** All three rules meet the same buyers with the same limits, and the two simple rules send the newest number too. On the sample, 2 is the best flat reserve from 0 to 8. Real buyers come in bursts, and these do not.

![An outage on one channel: how long it has refused updates, and what goes first when it is back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-stock-push-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[Four CSV tables] --> I[Input: checks each row]
  I --> P[Planner: reserve, risk, order]
  P --> H[Hour: buyers, delays, outage]
  H -->|stock and shown numbers| P
  R[Two simple rules] --> H
  H --> A[API] --> W[Page]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | PHP without a framework |
| Page | HTML, CSS and JavaScript without a build step |
| Tests | PHPUnit |

## Run it

Needs Docker. The image uses PHP 8.3.

```bash
docker build -t shared-stock-push-planner .
docker run --rm -p 8080:8080 shared-stock-push-planner
```

The tests need PHP 8.3 on your machine. Install the packages with Composer, then run `vendor/bin/phpunit`.

## Technical details

- **Code:** `src/Planner.php` decides, `src/Hour.php` plays the hour, `src/Poisson.php` holds the arithmetic. The tests check it against numbers worked out by hand.
- **Privacy:** the server works out each answer from the request and keeps nothing. Your tables stay in your browser between visits.
- **Outage:** the planner is told one minute after it starts and as soon as it ends. In between it expects the channel to stay away as long again.
- **Limits:** 300 rows a table and 20,000 buyers an hour. With large tables, **Play 100 hours** stops after about 8 seconds and says how many hours it played.
- **Tuning:** the planner counts listings that run out within 15 minutes as competing for updates. That value was chosen on the sample.
- **Not included:** connections to real channels, several warehouses, new deliveries during the hour, returns.
