# review-visit-matcher

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://review-visit-matcher-demo.tanglement.dev

![review matching screen](docs/screenshot.png)

A car dealer gets reviews from outside sites signed "Dana W." or "M. Torres", with no order number. Until someone knows which visit a review is about, the low rating never reaches the right advisor. This demo pulls the reviews, links each one to a repair order or a sale, and asks a person when it is not sure. All customers, staff, visits and reviews are invented.

## Try it

1. Press **Reset sample data**, then **Pull new reviews**. The line under the buttons reads *15 new, 1 changed, 1 already had, 1 set aside, 4 retries*.
2. Under **Needs a person**, find the review by **M. Torres**. Two customers fit it. Press **This visit** beside **RO-4106**. It moves to **Linked reviews**, marked *a person*.
3. Look at **Ratings by advisor and salesperson**. The lowest averages are at the top.
4. Press **Pull new reviews** again. It reads *0 new, 0 changed*: nothing is saved twice.
5. Scroll to **Set aside records**. One review arrived with 9 stars out of 5 and was kept out, with the reason.

## Why it is built this way

- A review is keyed by its source and the source's own id, and each page is saved together with the page cursor. A crash or a second pull repeats work but never duplicates or skips a review.
- A saved review and its matching job are written in one transaction. A worker takes jobs with `FOR UPDATE SKIP LOCKED`, so more instances can share the queue, and a failing job is retried with a growing delay.
- Matching is plain code with named reasons (name, vehicle, advisor, work done, days since the visit). An advisor can see why a review was put against them.
- The system links on its own only when one visit scores high and clearly ahead of the next. A wrong link blames the wrong person, so doubt goes to a human, and that answer is never overwritten.

## Technical details

- Java 21, Spring Boot 3.3, PostgreSQL through `JdbcClient`, schema managed by Flyway. One static HTML page calls the REST API.
- `GET /api/board`, `POST /api/pull`, `POST /api/reviews/{id}/decision`, `POST /api/reset`, `GET /health`.
- The two review sites are stand-ins served by the same app. They page their results, repeat and edit entries, and fail each page once (429 with `Retry-After`, or 503). The client really calls them over HTTP.
- `tools/threshold_report.py` (Python) compares automatic links against hand labels at several score thresholds, for tuning the cut-off.
- Tests: JUnit for the scoring rules; Spring Boot tests against a real PostgreSQL for retries, duplicate pulls, bad records, the queue and repeated decisions; Python unit tests for the report. All run in CI.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart.
- Not included: sign-in, real review-site or dealer-system connections, more than the two invented stores, cloud deployment scripts.

```sh
docker build -t review-visit-matcher . && docker run -p 8080:8080 review-visit-matcher
```
