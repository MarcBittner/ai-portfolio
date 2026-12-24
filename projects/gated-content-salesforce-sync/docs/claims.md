# Claims in the README of gated-content-salesforce-sync

- "A lead counts once Salesforce accepts it. The delivered number adds up leads with status synced, not forms sent on the site. In this demo, accepts means a simulator with a few required fields and value lists." | app/Leads/Delivery.php:14, app/Salesforce/SimulatedSalesforce.php:14 | Local app: choosing CA and saving moved the count from 26 to 27. PHPUnit test_a_fix_that_leaves_the_record_wrong_keeps_the_ticket_open passed: a refused lead stays failed
- "The key is the sponsorship plus the email address in lower case, unique in the database, and the same key goes to Salesforce. A reader who registers with a second email becomes a second lead." | app/Http/Controllers/ContentController.php:34, database/migrations/0001_01_01_000000_create_tables.php:45 | Pressed Download the paper twice in the local app: same Salesforce id, count went up by one. Read the key: it holds the email, so another email makes another lead
- "Only temporary errors are tried again. A locked row, a request limit or an outage gets up to three attempts. A data error opens a ticket at once. The attempts follow each other without a pause, so a longer outage ends as a ticket too." | app/Leads/LeadSync.php:11, app/Leads/LeadSync.php:36, app/Salesforce/SalesforceError.php:9 | PHPUnit SalesforceTest passed: locked row sent twice, data error sent once, outage stopped after three. Read the loop: no pause
- "Behind: tickets and behind: demand are different problems. If the stuck leads would close the gap, fixing them is enough. If not, the paper needs more readers. The target assumes an even pace over the campaign, so a slow start reads as behind." | app/Leads/Delivery.php:45, app/Leads/Delivery.php:37 | Local app after reset: first campaign 26 + 6 stuck against 32 due, "behind: tickets"; another 7 + 1 against 16 due, "behind: demand"
- "Guests do not receive the paper. The server leaves the text out of its answer until someone signs in, so it is not hidden in the page. Registering is open, and the email address is not confirmed." | app/Http/Controllers/ContentController.php:23, app/Http/Controllers/SessionController.php:30 | Asked /api/articles without a session: body is null. PHPUnit test_paper_body_is_gated_behind_sign_in passed. Registering in the local app asked for no confirmation
- "The first campaign shows 26 of 40 delivered, 6 stuck, behind: tickets." | tests/Feature/DeskTest.php:15 | Read it in the local app after Reset sample data
- "14 PHP tests cover the desk, readers and the Salesforce client." | tests/Feature/DeskTest.php:8, tests/Feature/ReaderTest.php:9, tests/Feature/SalesforceTest.php:12 | vendor/bin/phpunit: OK (14 tests, 42 assertions), on SQLite and on MariaDB 11
- "4 more cover the front end." | web/tests/api.test.ts:9 | npm test: 4 passed
- "Register and sign-in are limited to ten tries a minute, that button is not." | routes/web.php:18 | Read the routes: throttle:10,1 on register and login, none on login/demo-staff
- "Pressing download again reuses the same record." | app/Http/Controllers/ContentController.php:33, app/Http/Controllers/ContentController.php:40 | Pressed download twice, five minutes apart, in a PHPUnit probe: one lead, same Salesforce id, attempts still 1, update time unchanged

## Not run

- The live address: this network refuses it, so the Try it steps were done on a local copy of the same code instead.
- docker build, docker run and docker compose up: the image installs MariaDB from the Debian package server, which this network refuses. The same code was run with php artisan serve against a mariadb:11 container instead.
- The Composer and PHPUnit commands were run as printed, with this sandbox's proxy settings added to the first one.

## Pictures

- docs/main.webp and docs/after.webp are pending: a later script takes them. None were made here.

## Unsure

- Nothing left in the README that could not be shown in the code or a local run.
