# Claims checked

- "A repeated request returns the first case." | app/Http/Controllers/CaseController.php:25 | same key twice on a local run and live: 201 then 200; different body: 409
- "Each prescription keeps one message id across attempts." | database/schema.sql:35 | live: retry after lost reply showed 2 times, 1 order
- "The approval is saved before the pharmacy is called." | app/Http/Controllers/DeskController.php:56 | live: lost reply left the case approved and the prescription retrying
- "The queue has a partial index." | database/schema.sql:21 | live query plan: cases_waiting_idx 7 pages, sequential scan 777
- "The seed adds 50,000 past cases so the query plan has something to measure." | config/demo.php:6 | live plan reported 50005 rows
- "On these routes a partner sees only its own cases. The desk needs no key and shows both partners." | app/Http/Controllers/CaseController.php:66 | vendor/bin/phpunit: 14 tests passed, partner isolation among them

## Not run

The Try it steps were run on the live address and on a local copy. phpunit ran against a postgres:17 container. No Docker image was built.

## Pictures

pending

## Unsure

none
