# medication-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://medication-release-gate.demo.tanglement.ai

![release gate screen with a blocked release](docs/screenshot.png)

A hospice orders medication for a patient, and a bad release or a lost database can make it arrive late. This demo answers the three questions to settle first: are test and production built the same way, is the new release safe to ship, and can we get the orders back if the database is lost. The orders, releases and security advisory are all invented.

## Try it

1. Press **Reset demo**. Two cells in the environment table are red, each with the reason under the table.
2. Choose release **4.2.0** and press **Run gate**. It is blocked. The table shows urgent overnight orders that would wait up to 9 hours instead of 2.
3. Press **Write the on-call note with AI** for a list of what to fix. The line under the note says whether a model or the fixed template wrote it, and why.
4. Press **Fix test.php_version** and **Fix prod.backup_retention_days**, choose **4.2.1**, press **Run gate**, then **Deploy to production**. Press **Roll back** to return to 4.1.0.
5. Untick **Ship the order journal between backups** and press **Run restore drill**: 40 orders are lost. Tick it again and rerun: none are lost.

## Why it is built this way

- The new routing rules are judged by replaying the same orders through the live rules and the new ones. A test written for the new code can share its mistake; today's behaviour cannot.
- The server refuses a blocked deploy. The buttons are only a convenience, and the pipeline runs the same check from the command line.
- The drill really deletes a database and rebuilds it, then compares a fingerprint of every row. A backup nobody has restored is a guess.
- A model may write the note, but code checks it: every blocker named with an action, and the release never cleared. Otherwise the fixed template is shown.

## Technical details

- PHP 8.3 and Composer, served by Nginx and PHP-FPM in one Docker image that runs as a non-root user. Plain JavaScript front end.
- The environment check reads the `.tfvars` files in `infra/envs` against `infra/policy.json`. The security check reads each release's `composer.lock`, `Dockerfile` and `env.example`.
- The restore drill uses throwaway SQLite files, so its restore time says nothing about a production database.
- `bin/gate.php 4.2.1` exits 1 when blocked. `/health` and `/metrics` are there for monitoring; alerts are JSON log lines.
- The Terraform in `infra`, the manifest in `k8s` and the GitHub Actions file in `pipeline` are examples. Nothing applies or runs them, and Deploy only records the live version.
- Tests (PHPUnit) cover the environment findings, both releases, the refused deploy and rollback, the drill with and without the journal, and the note check.
- Not included: sign-in, real AWS resources, sending alerts. Visitors share one state, which resets on restart. `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint; without it the template is used.

```sh
docker build -t medication-release-gate . && docker run -p 8080:8080 medication-release-gate
```
