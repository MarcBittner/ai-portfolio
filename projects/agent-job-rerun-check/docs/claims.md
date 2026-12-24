# Claims and what was run

- "The verdict is **Do not merge**: if the worker dies after line 24, the supplier gets the order twice." | tests/RerunTest.php:12 | PHPUnit, and the button pressed in Chromium
- "The app executes this job with SQLite and a pretend supplier, breaks it in the same 6 places and counts what arrived." | tests/RealRunTest.php:27 | PHPUnit, and the button pressed: 6 of 6 rows agree
- "The transaction undoes the charge but not the order, the key is new on every try, and `chunk()` skips 300 of the 600 orders." | tests/ScaleTest.php:77 | PHPUnit ran the job on 600 rows in SQLite: 300 were sent
- "Under **Tables, rows and indexes**, change `unique order_id` to `index order_id`: two workers now charge twice." | tests/RerunTest.php:50 | PHPUnit, and typed into the page in Chromium
- "The rules read it like the first version, and the page lists what failed." | tests/ApiTest.php:76 | PHPUnit with a faked model, and the container with a local stand-in for the model
- "An order, row or mail that is gone fails the check." | tests/ApiTest.php:85 | PHPUnit: the charge cut out of the answer
- "**Code it does not understand is not cleared.**" | tests/RerunTest.php:165 | PHPUnit with 6 kinds of code; two calls on one line can hide each other, so the README says so
- "The tests break the 5 samples in Laravel and compare the counts." | tests/RealRunTest.php:27 | PHPUnit, with and without the unique index
- "A test runs 600 real orders and compares the number of queries." | tests/ScaleTest.php:77 | PHPUnit: 1,801 queries for the first try, 607 for the second, where the estimate says 606
- "**Limits:** 60 KB of code and 60 steps per job." | tests/ApiTest.php:120 | PHPUnit with 2,000 calls and 4,000 nested conditions
