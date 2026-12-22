# nonprofit-donation-form-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A donation form for a nonprofit: one-time and recurring gifts, optional fee cover, and receipts. The problem it
works on is trust at the moment of giving. A donor whose connection drops must be able to press the button again
without paying twice, and a nonprofit must see totals that add up. The food bank and its supporters are made up.

**Live:** https://nonprofit-donation-form-desk-demo.tanglement.dev

## Try it (two minutes)

1. Press **Give** with the fields empty. Each field says what is wrong and focus moves to the first one.
2. Choose the test card that **charges, then the connection drops**, and give. Press **Try again**: one receipt, one charge.
3. Give **monthly** twice with one email. The second time the form offers a one-time gift instead of a duplicate plan.
4. From the receipt, change or cancel the recurring gift.
5. In **Nonprofit view**, switch the supporter table between the N+1 version and the joined query and compare the statement counts.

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
