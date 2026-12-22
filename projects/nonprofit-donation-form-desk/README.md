# nonprofit-donation-form-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Live: https://nonprofit-donation-form-desk-demo.tanglement.dev

![donation form with a campaign, amounts and donor fields](docs/screenshot.png)

A nonprofit loses trust when a donor is charged twice, or when its totals do not add up. This donation form takes
one-time and recurring gifts, and a donor whose connection drops can safely press the button again. The food bank and
its supporters are invented, and no money moves.

## Try it

1. Leave the fields empty and press **Give $35.00**. Each field says what is wrong and the cursor moves to the first one.
2. Fill in **Name** and **Email**, set **Card** to **Test card that charges, then the connection drops**, and give. Press **Try again**: you get one receipt and "Charges for this request: 1".
3. Set **Card** to **Test card that approves**, choose **Monthly** and give. Give monthly again with the same email: the form says you already give monthly and offers **Give once instead**.
4. Open **Change or cancel this gift** under the monthly receipt. Enter a new amount and press **Change amount**, then press **Cancel this gift**.
5. Open **Nonprofit view**. Switch between **Joined query** and **N+1 version** and compare the SQL statement counts.

## Why it is built this way

- Each gift carries a request key with a unique index in the database, so a retry finds the first charge instead of making a second.
- A partial unique index allows one active plan per donor, campaign and frequency, so a double click cannot create two.
- The server recalculates the total, including the card fee, and rejects a gift if the browser showed a different figure.
- The form is plain JavaScript with no framework. Where no script is needed, it is ordinary Rails forms and a Turbo frame.

## Technical details

| Area | How |
|---|---|
| Form | Plain JavaScript module (`app/javascript/donation_form.js`), no framework; semantic HTML; CSS design tokens |
| Server | Rails 8.1 controllers, Active Record, ViewComponent |
| No script needed | Turbo frame for the query comparison; ordinary Rails forms to change or cancel a gift |
| Database | PostgreSQL: unique index on the request key, partial unique index for one active plan, check constraint on amounts, joins and grouped aggregates |
| Tests | Minitest with fixtures (`bin/rails test`), one test per failure listed below |

Failures the tests guard: a retry charging twice; a lost response losing the gift; a request key reused for a
different amount; a declined card leaving a plan behind; a duplicate monthly plan; the browser and server disagreeing
on the total; the joined report drifting from the simple one.

Limits: payments are simulated, so there is no processor, webhook or real receipt email, and recurring charges are
not run on a schedule. Telling a visitor that an email already has a recurring gift reveals that fact; a production
form would send a sign-in link to that address instead.

Run it: `docker build -t donation-form . && docker run -p 8080:8080 donation-form`
