# Medication Order Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://medication-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-009639?logo=nginx&logoColor=white)

A hospice orders medication for patients, and a bad release or a lost database can make it
arrive late. This app checks that the environments match, that a new release is safe to ship,
and that the orders can be restored.

**Live demo: [medication-release-gate.demo.tanglement.ai](https://medication-release-gate.demo.tanglement.ai)**

The orders, releases and security advisory are invented.

![A blocked release with its reasons and the urgent orders that would wait longer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medication-release-gate/docs/main.webp)

## Try it

1. Press **Reset demo**. Two cells in the environment table turn red, with the reason for each under the table.
2. Choose release 4.2.0 and press **Run gate**. It is blocked. A table shows urgent overnight orders that would wait up to 9 hours instead of 2.
3. Press **Write the on-call note with AI**. The line under the note says whether a model or the fixed template wrote it.
4. Press the two buttons that start with "Fix". Choose 4.2.1, press **Run gate**, then **Deploy to production**. **Roll back** returns to 4.1.0.
5. Untick **Ship the order journal between backups** and press **Run restore drill**: 40 orders are lost. Tick it, run again, and none are lost.

## What it does

One page with these parts.

| Part | What it does |
|---|---|
| Environments | Compares the variable files for dev, test and production against a policy, with a fix button per finding |
| Release gate | Lists each blocker for a release, then deploys or rolls back the recorded version |
| Restore drill | Deletes a throwaway orders database, restores it from backup and journal, and counts lost orders |
| Alerts and log | The latest entries, with alerts in red |

## How the AI is kept honest

- **Code checks the model's note before showing it.** A draft that leaves out a blocker's id is rejected. The limit: passing the check does not show that the advice is right.
- **The server refuses a blocked deploy.** The same gate runs for the deploy call and for the command line. The limit: there is no sign-in, and a deploy here records the live version and ships nothing.
- **New routing rules are judged by replaying orders.** The baseline rules in `releases/current` and the new ones each route 336 generated orders, and each difference counts. The limit: the orders vary by hour, weekend and urgency.
- **The restore drill really deletes a database.** It copies the backup back, replays the journal and counts what is missing. The limit: it is a small `pdo_sqlite` database file, so its restore time says nothing about production.

![The restore drill losing 40 orders without the journal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medication-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[PHP app]
  P[bin/gate.php] --> G[Release gate]
  A --> G
  A --> E[Environment check]
  A --> D[(Drill database files)]
  A --> N[Note check]
  N -->|optional| M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | PHP with Composer |
| Screen | One static page with its own script |
| Serving | Nginx and PHP-FPM in one container image |
| Data | A state file, and `pdo_sqlite` database files for the drill |
| Tests | PHPUnit |

## Run it

Needs PHP 8.3 with `pdo_sqlite`, and Composer. Run these from `projects/medication-release-gate`, then open http://localhost:8080.

```bash
bash -c 'composer install'
bash -c 'vendor/bin/phpunit'
bash -c 'php -S localhost:8080 -t public public/index.php'
```

The gate also runs from the command line:

```bash
bash -c 'php bin/gate.php 4.2.1'
```

With the files as they are, that prints BLOCKED and exits 1, because two environment findings stand.

## Technical details

- **Environment check:** reads the `.tfvars` files in `infra/envs` against `infra/policy.json`.
- **Security check:** compares each release's `composer.lock` with the invented advisory list, and reads its `Dockerfile` and `env.example`.
- **Model:** set `LLM_GATEWAY_URL` to the address of a chat completions service. Without it the fixed template is used.
- **State:** one state shared by all visitors. `/health` and `/metrics` are there for monitoring.
- **Examples only:** the Terraform in `infra`, the manifest in `k8s` and the workflow in `pipeline`. This project does not apply or run them.
- **Tests:** PHPUnit covers the environment findings, both releases, the refused deploy and rollback, the drill and the note check.
- **Not included:** sign-in, real cloud resources and sending alerts.
