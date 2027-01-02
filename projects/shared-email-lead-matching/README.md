# One shared email, two people who both need a call

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-email-lead-matching-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![WordPress](https://img.shields.io/badge/WordPress-21759B?logo=wordpress&logoColor=white)](https://wordpress.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A website passes call requests to a sales team's customer list. A rule meant to remove doubles can
remove a person, such as a husband or wife with a shared email. This WordPress plugin shows who each
rule leaves uncalled, and sends every request exactly once.

**Live demo: [shared-email-lead-matching-demo.tanglement.dev](https://shared-email-lead-matching-demo.tanglement.dev)**

Everything here is made up. Salesforce is played by a small stand-in.

![The result for one week, with the people nobody calls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-email-lead-matching/docs/screenshot.png)

## Try it

1. Press **Show who gets a call**. Of 198 people, 16 get none and 10 get two. **Nobody calls them** shows the two requests side by side.
2. In **Count two requests as one person when**, choose **the name fits, and the email or the phone is the same; unclear ones go to a colleague**. Press the button again: nobody is left uncalled, 6 get two calls, and 2 pairs go to a colleague. The line **Before** keeps the old figures.
3. Read **For a colleague**: "V. Holloway" on a shared email could be more than one person.
4. Open **The plugin's code**, then press **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| Form `[lead_request_form]` | Errors beside each field, a spoken thank-you, phone numbers as typed |
| REST route `lead-matching/v1/requests` | Checks fields, stops robots, limits each address |
| Worker | Decides who is who, sends, retries what can heal |
| Settings page | The rule, and the list for a colleague |

The demo shows a saved run of the plugin on WordPress with SQLite. It runs no PHP, and no rule is written a second time.

## Why it is built this way

- **Two questions, two classes.** "Same press of the button?" is answered by a random id made when the form opens (`PressIdentity`). "Same person?" is answered by the chosen rule, only for a new press (`PersonMatcher`).
- **Stored before "Thank you".** One row holds the request and its sending job, so one insert keeps both.
- **Sending twice changes nothing.** The worker uses update-or-create by External ID. The run loses answers, answers busy and over the limit, kills a worker after a send and runs two at once. Each request is in the list once.
- **Unclear never overwrites.** The name rule keeps such a pair as two entries with a note. A double call is a nuisance; a missed one loses a customer.
- **The page cannot drift from the plugin.** A test compares a fingerprint of the plugin's files with the one saved in the results.

![The pairs the name rule cannot tell apart](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-email-lead-matching/docs/detail.png)

## The made-up week

240 requests, 198 people to call. A person is the one the call is about, so a daughter asking for both parents counts as two. It holds 15 couples (6 sharing an email, 6 a phone, 3 both), parents, children, nicknames, typing mistakes and namesakes. The counts depend on this mix, and real weeks need not look like it.

Uncalled per rule: email 16, phone 14, either 22, name 0. A simpler rule sometimes beats the name rule, and the page names those people.

A second week with other names was made from another seed and run once. The same author wrote its name lists, so it is not a blind test. Name rule: 190 get one call, 0 none, 8 two, 2 pairs to a colleague. The misses:

- Antoinette Isley and Paulette Kessler: a relative asked for them too.
- Henrietta Fujimoto and Henrietta Zielinski: "Hettie" is not in the nickname list.
- Estelle Huxley and Boyd Quarles: new email and new phone.
- Lucille Dunaway and Rosalie Oglesby: only an initial, sent to a colleague.

## Who runs it this way

The network refused these pages, so none was opened. They are leads to check.

- [Email-keyed contacts](https://knowledge.hubspot.com/records/deduplication-of-records), the model for the first rule; that product has other ways to clean up too
- [Matching and duplicate rules](https://trailhead.salesforce.com/content/learn/modules/sales_admin_duplicate_management/sales_admin_duplicate_management_unit_2)
- [Outbox](https://microservices.io/patterns/data/transactional-outbox.html) and [sender-made keys](https://docs.stripe.com/api/idempotent_requests)
- [Link, no link, possible link](https://en.wikipedia.org/wiki/Record_linkage)
- [Upsert by External ID](https://developer.salesforce.com/docs/platform/api-rest/guide/dome-upsert.html): the stand-in follows it as far as known, never checked against a real Salesforce
- [Forms for older people](https://www.nngroup.com/articles/usability-for-senior-citizens/)
- [WP-Cron](https://developer.wordpress.org/plugins/cron/), [REST routes](https://developer.wordpress.org/rest-api/extending-the-rest-api/adding-custom-endpoints/), [plugin tables](https://developer.wordpress.org/plugins/creating-tables-with-plugins/)

## Architecture

```mermaid
flowchart LR
  F[Form shortcode] --> R[REST route] --> T[(Plugin table)]
  T --> W[Worker: match, then send] --> S[Salesforce stand-in]
  T --> J[Saved results] --> P[Python page]
```

## Stack

| Layer | Choice |
|---|---|
| Plugin | PHP 8, WordPress REST API, `dbDelta`, WP-Cron |
| Data | WordPress database; SQLite in the run |
| Page | Python 3.11 standard library, plain HTML, CSS and JavaScript |
| Tests | PHPUnit, pytest, ruff |

## Run it

Needs Python 3.11, PHP 8.2 or newer and Composer.

```bash
pip install -e ".[dev]" && composer install
vendor/bin/phpunit && pytest -q
PORT=8080 python -m callpage
```

To repeat the run, unpack WordPress and its SQLite integration plugin outside the repository, then:

```bash
run/wordpress.sh <wordpress> <sqlite-plugin> <work-dir> data/week1.json data/results.json
```

WP-Cron runs only when somebody visits, so a quiet night sends nothing. On a real site set `DISABLE_WP_CRON` and let the system call it: `* * * * * curl -s https://your-site/wp-cron.php >/dev/null`.

## Technical details

- **Privacy:** the demo takes no input but the menu, stores nothing and logs no requests.
- **Limits:** 10 requests per address in 10 minutes; a robot trap field and a three-second minimum.
- **Data:** `data/generate.php` makes both weeks; `data/cases.json` holds ten cases written before the matcher.
- **Tests:** each case and fault, refused fields named, same id with other content.
- **Assumption:** each entry gets one call, to the name it carries.
- **Left out:** page speed and field mapping repair, each its own tool.
- **Main choice:** match in the plugin's table before sending. The option not taken is to send everything and clean up in the customer system.
- **Ten times the size:** compare by indexed email and phone instead of every entry, and use Action Scheduler for the queue.
- **People's data:** a real shop would hold it in its WordPress database and customer system, and owe notice, access and deletion under the privacy law that applies. Not built here.
