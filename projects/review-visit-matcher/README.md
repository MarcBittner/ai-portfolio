# Review to visit matcher

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://review-visit-matcher-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-007396?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A car dealer gets reviews signed "Dana W." or "M. Torres" with no order number, so a low
rating may never reach the right advisor. This app pulls the reviews, links them to
service or sale visits, and puts close calls to a person.

**Live demo: [review-visit-matcher-demo.tanglement.dev](https://review-visit-matcher-demo.tanglement.dev)**

All customers, staff, visits and reviews are invented. The first load after an idle spell can take about a minute.

![The reviews waiting for a person, with their suggested visits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/review-visit-matcher/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Pull new reviews**. The line under the buttons reads "15 new, 1 changed, 1 already had, 1 set aside, 4 retries".
2. Under **Needs a person**, find the review by M. Torres. Two visits fit. Press **This visit** beside RO-4106.
3. Under **Linked reviews** it now shows as linked by a person.
4. Press **Pull new reviews** again. It reads 0 new and 0 changed.
5. Scroll to **Set aside records**. One review arrived with 9 stars out of 5, and the reason is listed.

## What it does

| Part of the page | What it does |
|---|---|
| Needs a person | Reviews with suggested visits, their scores and reasons |
| Linked reviews | Each linked review, its visit, and whether rules or a person linked it |
| Ratings by advisor and salesperson | Average stars for each name, lowest first |
| No visit found | Reviews with no suggestion that fits |
| Pull log | What each recent pull added, changed, skipped and retried |
| Set aside records | Records kept out, each with a reason |

## Why it is built this way

- **A stored review is not added twice.** It is keyed by its source and that source's id, and each page is saved with the page position. Limit: after a finished pull, the next one starts at the last page and does not reread earlier ones.
- **A saved review and its matching job are written together.** A worker takes jobs with `FOR UPDATE SKIP LOCKED` and retries a failed one after a growing delay. Limit: after 5 failures the job is marked dead.
- **Each score shows its reasons.** Name, vehicle, staff name, work done and days since the visit add points. Limit: it is word matching, so a review that names none of these scores low.
- **A close call goes to a person.** The rules link alone only at a score of 0.70 or more that leads the next by 0.15. Limit: a review with no suggestion at 0.35 goes to **No visit found**, with no buttons.
- **A person's answer is kept.** The worker leaves it alone even if the review text changes. Limit: the page has no way to undo it, short of resetting the data.

![A review after a person linked it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/review-visit-matcher/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Static page] -->|REST| API[Spring Boot API]
  API --> Pull[Pull with retries]
  Pull --> Sites[Stand-in review sites]
  Pull --> DB[(PostgreSQL)]
  Worker[Matching worker] --> DB
```

## Stack

| Part | Used |
|---|---|
| API | Java 21, Spring Boot, `JdbcClient` |
| Database | PostgreSQL 16, Flyway migrations |
| Page | One static HTML file with plain script |
| Tuning | A Python report that compares links with hand labels |
| Tests | JUnit, Python unittest |

## Run it

You need JDK 21, Gradle, Python 3 and Docker for the database. From this folder:

```sh
docker run -d -p 127.0.0.1:5432:5432 -e POSTGRES_USER=app -e POSTGRES_HOST_AUTH_METHOD=trust -e POSTGRES_DB=postgres postgres:16
gradle test
python3 -m unittest discover -s tools
gradle bootRun
```

Then open http://localhost:8080 and pull. In a second terminal run `python3 tools/threshold_report.py`.

## Technical details

- **Window:** only visits at the same store, closed from 0 to 14 days before the review, are scored. Up to 3 suggestions at 0.35 or more are kept.
- **Taken visits:** a visit linked to another review is not offered to the rules.
- **Stand-ins:** the two review sites are served by the same app. Each page fails once, with 429 or 503, and the client retries.
- **Access:** there is no sign-in, and visitors of the live demo share the data.
- **Tests:** they cover scoring, retries, duplicate pulls, bad records and a person's answer. The tests clear the database they run against.
- **Not included:** real review sites, a real dealer system and more than two stores.
