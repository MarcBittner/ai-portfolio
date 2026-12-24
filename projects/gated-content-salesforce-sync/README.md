# Sponsored papers and the leads Salesforce refused

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gated-content-salesforce-sync-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![MariaDB](https://img.shields.io/badge/MariaDB-003545?logo=mariadb&logoColor=white)](https://mariadb.org/)

A publisher is paid for each government or education reader who downloads a sponsored paper.
When Salesforce refuses some of those leads, the campaign falls behind and nobody sees why. This
desk shows which campaigns are behind, names the field to fix, and sends the lead again.

**Live demo: [gated-content-salesforce-sync-demo.tanglement.dev](https://gated-content-salesforce-sync-demo.tanglement.dev)**

All sponsors, readers and organisations are invented, and Salesforce is simulated.

![Sponsorship lead desk with campaigns and open sync tickets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gated-content-salesforce-sync/docs/main.webp)

## Try it

1. Press **Sign in as ad ops (demo)**, then **Reset sample data**. The first campaign shows 26 of 40 delivered, 6 stuck, "behind: tickets".
2. Under **Open sync tickets**, press the first ticket. Under **State**, where the record says "California", choose **CA**. Press **Save and retry sync**. The ticket closes and the campaign moves to 27.
3. Press **Sign out** and open **Reader library**. Fill in **Register to read** with invented details, an email ending in `.example` and **Local government** as **Organisation type**. Press **Create account**. The full papers appear.
4. Press **Download the paper** on the first paper. The page thanks you and shows a Salesforce id. Press it again: the id is the same. On **Ad ops desk** your name leads **Latest in Salesforce**, and the campaign went up by one.
5. Sign out, sign in as ad ops again and open **Content (CMS)**. Change a **Title** and press **Save**. The new title shows in **Reader library**.

## Screens

| Screen | What it does |
|---|---|
| Sponsorship lead desk | Under **Ad ops desk**: progress of each campaign, open tickets with the field to fix, latest leads in Salesforce |
| Library | Under **Reader library**: paper summaries for guests, full papers and downloads after registering |
| CMS | Under **Content (CMS)**: ad operations edit, publish and unpublish the sponsored papers |

## Why it is built this way

- **A lead counts once Salesforce accepts it.** The delivered number adds up leads with status `synced`, not forms sent on the site. In this demo, "accepts" means a simulator with a few required fields and value lists.
- **Pressing download again reuses the same record.** The key is the sponsorship plus the email address in lower case, unique in the database, and the same key goes to Salesforce. A reader who registers with a second email becomes a second lead.
- **Only temporary errors are tried again.** A locked row, a request limit or an outage gets up to three attempts. A data error opens a ticket at once. The attempts follow each other without a pause, so a longer outage ends as a ticket too.
- **"Behind: tickets" and "behind: demand" are different problems.** If the stuck leads would close the gap, fixing them is enough. If not, the paper needs more readers. The target assumes an even pace over the campaign, so a slow start reads as behind.
- **Guests do not receive the paper.** The server leaves the text out of its answer until someone signs in, so it is not hidden in the page. Registering is open, and the email address is not confirmed.

![A ticket with the refused field marked and the value Salesforce expects](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gated-content-salesforce-sync/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  V[Vue screens] --> A[Laravel API]
  A --> D[(MariaDB)]
  A --> L[LeadSync]
  L --> K{SALESFORCE_INSTANCE_URL set?}
  K -->|no| S[SimulatedSalesforce]
  K -->|yes| H[HttpSalesforce]
  S --> D
  L -->|refused| T[Ticket on the desk]
  T -->|fixed by ad ops| L
```

`LeadSync.php` decides what is tried again. `Delivery.php` works out the pace of each campaign with one SQL query.

## Stack

| Layer | Choice |
|---|---|
| Server | PHP, Laravel 12, Apache |
| Database | MariaDB |
| Front end | Vue, Vue Router, Pinia, TypeScript, Vite |
| Tests | PHPUnit, Vitest |

## Run it

Needs Docker. For the tests, also Node.js. Run from this folder, then open http://localhost:8080.

```sh
docker build -t lead-desk .
docker run -p 8080:8080 lead-desk
```

`docker compose up` runs the app and MariaDB in two containers instead. The tests:

```sh
docker run --rm -v "$PWD:/app" composer:2 install --ignore-platform-reqs
docker run --rm -v "$PWD:/app" -w /app php:8.3-cli vendor/bin/phpunit
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** registering accepts only addresses ending in `.example`, and passwords are stored hashed. The desk can be read without signing in, including lead names. Changes need the ad ops role.
- **Access:** the demo button signs in any visitor as ad ops. Register and sign-in are limited to ten tries a minute, that button is not.
- **Limits:** visitors share the data. The sample campaigns are rebuilt on each new day.
- **Real Salesforce:** `HttpSalesforce.php` sends the update over HTTPS when `SALESFORCE_INSTANCE_URL` and `SALESFORCE_ACCESS_TOKEN` are set. It is tested against faked answers only.
- **Tests:** 14 PHP tests cover the desk, readers and the Salesforce client. 4 more cover the front end.
- **Not included:** a file to download, email delivery, separate staff accounts.
