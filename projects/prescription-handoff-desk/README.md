# Prescription hand-off desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prescription-handoff-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A telehealth brand sends a patient case, a clinician approves it, and a pharmacy has to fill it.
Pharmacy systems drop replies, go down and repeat themselves, which can mean two orders or none.
This desk aims at one order and shows where the latest prescriptions are.

**Live demo: [prescription-handoff-desk-demo.tanglement.dev](https://prescription-handoff-desk-demo.tanglement.dev)**

All patients, brands, clinicians and prescriptions are invented. The pharmacy is a stand-in inside the app.

![The review queue and the prescriptions sent to the pharmacy](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prescription-handoff-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Send new case**, then **Send the same request again**. The first answer is 201. The second is 200 with the same case id.
2. Set **Pharmacy behaviour** to **Takes the order but the reply is lost**. Leave **Approve as** on Dr. Rivera and press **Approve and send** on case NS-4411. It shows retrying, and the error list gains a timeout.
3. Press **Retry now**. The status turns sent, and the pharmacy column reads 2 times, 1 order.
4. Press **Pharmacy says shipped**, then **Pharmacy says filled**. The late update is ignored. Then press **Approve and send** on HW-9027: Dr. Rivera is refused because the patient is in Florida.
5. Press **Run the query plan**. The queue query reads a few pages through its index, against hundreds with index scans off.

## What it does

| Part | What it shows |
|---|---|
| A partner brand sends a case | The request with its key, and the response |
| Clinician review queue | Waiting cases, the pharmacy behaviour and who approves |
| Prescriptions sent to the pharmacy | Status, attempts and what the pharmacy received |
| Errors, grouped by cause | Each kind of failure with a count and what to do |
| Is the queue query still fast? | The query plan with and without the index |

## Why it is built this way

- **A repeated request returns the first case.** A partner sends a key, and a lock makes copies wait for each other. The limit: extra fields are not compared.
- **Each prescription keeps one message id across attempts.** That is how the pharmacy recognises a resend. The limit: this relies on the pharmacy honouring the id, as the stand-in does.
- **The approval is saved before the pharmacy is called.** A failed send leaves the decision in place. The limit: after 5 attempts the prescription waits for a person.
- **The queue has a partial index.** It covers waiting cases only, so finished cases do not grow it. The limit: it helps queries on waiting cases, not others.

![The query plan with and without the index](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prescription-handoff-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Partner brand] -->|key and case| A[Laravel API]
  U[Desk page] --> A
  A --> D[(PostgreSQL)]
  A -->|approved| S[Delivery] --> F[Pharmacy stand-in]
  F -->|signed update| A
  R[Retry command] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Server | PHP with Laravel |
| Database | PostgreSQL, with row locks and a partial index |
| Page | One Blade page that calls the JSON API |
| Tests | PHPUnit |

## Run it

You need a recent PHP (the image uses 8.3) with the PostgreSQL extension, Composer and an empty PostgreSQL database.
Install the packages with composer install; the tests run with vendor/bin/phpunit. Both the tests and the seed step drop and rebuild the app's tables there.

```sh
export DATABASE_URL=postgresql://app@localhost:5432/app SESSION_DRIVER=array CACHE_STORE=array
sh start.sh
```

Then open http://localhost:8080. The script seeds the data, serves the page and retries due sends each minute.

## Technical details

- **Partner API.** `POST /api/v1/cases`, `GET /api/v1/cases` and `GET /api/v1/cases/{id}` with an `X-Partner-Key` header. On these routes a partner sees only its own cases. The desk needs no key and shows both partners.
- **Pharmacy updates.** `POST /api/v1/webhooks/pharmacy` checks an HMAC-SHA256 signature. A repeated event id is ignored, and a status does not move back.
- **Retries.** After a failed send the wait is 2, 4, 8 and then 16 minutes. A rejection is not retried.
- **Secrets.** The partner keys and the default webhook secret are public demo values.
- **Data.** The seed adds 50,000 past cases so the query plan has something to measure.
- **Not included.** Clinician sign in, a real pharmacy, a queue worker or schema migrations.
