# client-app-upkeep-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://client-app-upkeep-desk-demo.tanglement.dev

![change board for the firm's applications](docs/screenshot.png)

A firm runs a few applications for itself and its clients, looked after by a part-time PHP contractor. The firm needs to see each fault or change go from design to support, know it was tested, find it written down and stay within the agreed hours. This desk does that in PHP with Symfony. The applications, clients and figures are invented.

## Try it

1. Press **Reset sample data**. The board shows five requests, one in each stage, and **Contractor hours this week: 8.5 of 25**.
2. On **Large uploads are lost without a message**, enter `14` in **Tests passed** and `1` in **Tests failed**, then press **Move to Deploy**. It is refused. Change **Tests failed** to `0` and press it again. The card moves to *Deploy*.
3. On **Monthly invoice skips entries from the last day**, press **Release** with **Documentation line** empty. It is refused. Type `Invoices now include entries from the last day of the month.` and press **Release**. The card moves to *Live and supported*.
4. Press **Time and billing** next to **Documentation**. Your line is at the top of **What changed**. Press **Back to the board**.
5. On **Export the scorecard as a PDF for clients**, enter `20` in **Hours** and press **Log hours**. It is refused, because only 16.5 of the 25 hours are left.

## Why it is built this way

- A request moves one stage at a time, and each stage asks for its proof: an acceptance check, a Git branch, a clean test run, then a documentation line. The server enforces this, so the record can be trusted later.
- The release itself writes the documentation line into the application's change log. Documentation cannot be left for later.
- The line is limited to 140 characters, which keeps the log short enough to read.
- The weekly limit is checked under a database lock, so two entries saved at once cannot both slip past it.

## Technical details

- PHP 8.3, Symfony 7 with Doctrine ORM, PostgreSQL 15, Twig and jQuery.
- The stage rules live in one entity, `src/Entity/WorkItem.php`. The server returns the redrawn board and a few lines of jQuery put it on the page.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. The data is reset on every start.
- PHPUnit tests drive the HTTP endpoints against a real PostgreSQL and run in CI.
- Not included: sign-in, database migrations, links to a real Git or deployment system, and weekly rollover of hours.

```sh
docker build -t client-app-upkeep-desk . && docker run -p 8080:8080 client-app-upkeep-desk
```
