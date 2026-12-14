# club-platform-change-review

A review desk for one change to a multi-tenant tee-sheet and membership platform written in PHP on Symfony components, with MySQL and AWS underneath. Pick a planned change, see what it does to the monthly AWS bill and to the database, and get an architecture decision record (ADR) the engineering team can act on.

**Live:** https://club-platform-change-review.demo.tanglement.ai · all numbers come from a fixed sample scenario; nothing here is a quote.

## Try this (about three minutes)

1. **Pick the change.** "Tee-time release at 7:00 am" is selected: five times the peak traffic in the first 90 seconds. Press "Estimate cost". The table shows each AWS line today and with the change, and the monthly delta.
2. **Add the levers.** Tick "Redis read-through cache" and "1-year compute savings plan", estimate again. The database drops two instance sizes and the delta falls; the page also shows the delta without the levers.
3. **Review the SQL.** The default query is the open-slots lookup on the 18-million-row tee-time table. Press "Review query": it names the missing composite index, in the right column order, with an online `ALTER TABLE`.
4. **Other queries.** Pick the member bookings query (a function on the date column), the front-desk name search (leading wildcard and a deep `OFFSET`) and the notification worker query.
5. **Write the ADR.** Press the button: context, decision, database consequences and the cost, as markdown.

## Why it is built this way

- An architect's cost estimate has to be explainable line by line, so the estimator is plain code over a price table, not a model.
- Database load drives the instance size: peak requests times queries per request, minus what a cache absorbs, picks the smallest MySQL class that fits.
- Index advice follows one rule a reviewer can check: equality columns first, then one range column, then the sort column.
- The query review reads SQL text against a fixed sample schema. It does not run `EXPLAIN` on a live MySQL, and the page says so.

## Run it locally

```bash
cd projects/club-platform-change-review
composer install
php -S 127.0.0.1:8080 -t public public/index.php
vendor/bin/phpunit
```

## Technical details

- **Stack:** PHP 8.3, Symfony HttpFoundation and Routing components, PHPUnit 11. No database, no framework bundle; state is the request.
- **Routes:** `GET /`, `GET /health`, `GET /api/scenarios`, `GET /api/estimate?scenario=&cache=&savings_plan=`, `POST /api/query-review` (`{"sql": "..."}`), `GET /api/adr?scenario=&cache=&savings_plan=`.
- **Cost model** (`CostEstimator`, `Pricing`): ECS Fargate tasks at 40 requests per second each plus one spare, application load balancer, RDS MySQL Multi-AZ by sustained queries per second, gp3 storage, optional two-node Redis, NAT gateway, internet transfer. A savings plan discounts tasks and database by 30%.
- **Query review** (`QueryReviewer`): flags functions on columns, leading wildcards, deep offsets, `SELECT *`, missing `LIMIT`, and suggests a composite index.
- **Container:** multi-stage Dockerfile (composer, then `php:8.3-cli-alpine`), non-root, `$PORT`, 192 MB.
