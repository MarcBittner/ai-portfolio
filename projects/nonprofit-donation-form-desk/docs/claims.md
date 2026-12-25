# Claims checked

- "A retry of the same gift is not charged again." | app/services/donation_processor.rb:19 | six concurrent posts with one key on a local run: one 201, five 200; drop card then Try again in the page: one charge
- "One active plan per donor, campaign and frequency." | db/schema.rb:24 | six concurrent monthly posts with different keys: one 201, five 409
- "The report's two versions are compared by a test." | test/models/money_test.rb:13 | bin/rails test: 12 runs, 0 failures; page showed 1 and 76 SQL statements
- "A gift is $1 to $25,000. The fee model is 2.9% plus 30 cents." | app/models/donation_request.rb:12 | 0.5, 25000.01 refused in the page; $100 with fee showed $103.30
- "Set PGHOST and PGUSER, and a password variable if your server asks for one." | config/database.yml:4 | tests and server run with PGHOST and PGUSER set

## Not run

The Try it steps were run on a local copy (ruby:3.3 and postgres:17 containers), not on a live address: the old address redirects to the source on GitHub. No Docker image was built.

## Pictures

pending

## Unsure

none
