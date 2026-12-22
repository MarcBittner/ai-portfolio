# gated-content-salesforce-sync

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gated-content-salesforce-sync-demo.tanglement.dev

![sponsorship lead desk](docs/screenshot.png)

A publisher sells sponsorships: a company pays for each government or education reader who downloads its paper. Some of those leads are captured on the site but refused by Salesforce, so the sponsorship falls behind and nobody notices. This desk shows which ones are behind and why, and lets ad operations fix each refused lead and send it again. Every sponsor, reader and number is invented.

## Try it

1. Press **Sign in as ad ops (demo)**, then **Reset sample data**.
2. Under **Open sync tickets**, press **Mia Larsen**. Choose **CA** under **State**, then press **Save and retry sync**. The ticket closes and Northwind Security goes from 26 to 27 delivered.
3. Press **Sign out**, open **Reader library** and fill in **Register to read**: any names, an email ending in `.example`, a password of 8 characters or more, **Local government** as organisation type, then **Create account**.
4. Press **Download the paper** on the first article. Back on **Ad ops desk**, your name is at the top of **Latest in Salesforce**.
5. Press **Sign out** and **Sign in as ad ops (demo)** again. Open **Content (CMS)**, change the first **Title**, press **Save**, and see the new title in **Reader library**.

## Why it is built this way

- A lead counts as delivered only when Salesforce accepts it, so a form submission alone never makes a sponsorship look on pace.
- Each lead is sent with a key made from the sponsorship and the email address, so a retry or a second download updates one record.
- Temporary Salesforce errors are retried up to three times. Data errors are not: they open a ticket that names the field to fix.
- "Behind: tickets" and "behind: demand" are separated, because the first is a bug to fix and the second needs promotion.

## Technical details

- PHP 8.3 and Laravel 12 REST API on Apache, MariaDB, Vue 3 (Composition API, Vue Router, Pinia) with TypeScript and Vite.
- Session sign-in with CSRF protection, hashed passwords, rate limits on register and sign-in, and a staff check on every desk and CMS write.
- Salesforce is simulated in the running demo: it applies required-field and picklist rules and stores the records locally. The HTTP client for the real REST upsert is used when `SALESFORCE_INSTANCE_URL` and `SALESFORCE_ACCESS_TOKEN` are set, and is tested against faked responses only.
- Tests: PHPUnit on SQLite and on MariaDB, Vitest for the front end, a type check and a build.
- Not included: real email delivery, file downloads, several staff roles. Data resets on restart, and visitors share it.

```sh
docker build -t lead-desk . && docker run -p 8080:8080 lead-desk
```

`docker compose up` runs it with MariaDB in its own container.
