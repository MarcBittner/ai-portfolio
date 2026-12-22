# cut-line-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cut-line-release-desk-demo.tanglement.dev

![monthly cut line with delivery numbers](docs/screenshot.png)

An engineering manager for a hosting company's SSL, email, edge and firewall products has to say what ships this month, what does not, and whether today's release is safe. This desk puts those three calls on one page: a monthly plan with a cut line, a go or no-go for a change written by a coding agent, and the numbers that show where work waits. The team, the work and the figures are invented.

## Try it

1. Press **Reset sample data**. Set **Incident action days** to `20` and press **Recalculate**. The team now has 48 days instead of 62 and the red cut line moves up: **CDN: purge cache by tag** no longer ships.
2. Type a name in **Accepted by** and press **Record acceptance**. Then press the up arrow next to **CDN: purge cache by tag**. The page says the plan changed after it was accepted.
3. Under **Release go / no-go**, press **Run checks on this version**. Two of four checks fail: the proposed firewall rule lets strangers through. Press **Go** and it is refused.
4. Press **Send back and take the correction**, then **Run checks on this version** again. Fill in **Rollback step** and **On call for this release**, then press **Go**. The decision is logged with its evidence.
5. Scroll to **Where a change waits**. Waiting for review is the longest stage, longer than writing the change.

## Why it is built this way

- One cut line, not a tick box per item. Once an item does not fit, nothing below it is committed, even a small one, so priority order means something.
- The written risk statement is built from the plan, and an acceptance is tied to its exact text. A plan changed afterwards has to be accepted again.
- The release checks run the code shown on screen. The wrong version is kept in the repository on purpose, and the server refuses a go while a check fails.
- Delivery numbers are worked out from change records, split by AI-assisted and hand-written, so a claim about AI speed has to show up in lead time and failures.

## Technical details

- PHP 8.3 REST API (Symfony HttpFoundation and Routing), PostgreSQL through PDO with prepared statements.
- Vue 3 single page, built with Vite.
- One Docker image with its own PostgreSQL, or set `DATABASE_URL` to use another. Data resets on restart, and visitors share it.
- Delivery bands: deploy frequency (Elite daily, High weekly), lead time (Elite under a day, High under a week), change failure rate (Elite 5% or less, High 20% or less), time to restore (Elite under an hour, High under a day).
- Tests: PHPUnit for the cut line, the release gate, the firewall rule and the delivery numbers, with the API tests against a real PostgreSQL in CI. CI also builds the Vue app.
- Not included: sign-in, more than one team, a live connection to a repository or deploy pipeline. The firewall rule handles IPv4 only.

```sh
docker build -t cut-line-release-desk . && docker run -p 8080:8080 cut-line-release-desk
```
