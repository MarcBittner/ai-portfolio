# Claims

- "The checks read the code on screen." | src/Application/ReviewChange.php:33 | live: edited Progress.swift, the iPhone finding went away
- "PHP is tokenized where it counts fields and calls." | src/Domain/Rule/PhpSource.php:14 | phpunit 8 tests passed; code read
- "Fixed rules decide, not a language model." | src/Application/ReviewChange.php:27 | read the rule list; no model package in composer.json
- "Agent work needs a test file and a named reviewer." | src/Domain/Rule/ReviewStandard.php:28 | live: CH-101 stayed Blocked until a reviewer was chosen
- "Six sample changes with their verdicts" | src/Infrastructure/SampleChanges.php:1 | live: header read of 6
- "The header reads '1 of 6 ready to ship' and CH-101 is Blocked for three reasons." | src/Domain/Rule/ReviewStandard.php:28 | live walk
- "The change turns Ready to ship and the header reads '2 of 6'." | web/src/App.vue:20 | live walk
- "A review takes up to 12 files in a request of up to 60,000 bytes." | src/Infrastructure/ReviewController.php:34 | read the controller

## Not run

- `docker build`: images are not built on this machine.
- PHP 8.3: tests ran on PHP 8.6. Ran without Docker: composer install, PHPUnit (8 passed), PHPStan, the web test and build, and the built-in server answered /health.

## Pictures

pending

## Unsure

none
