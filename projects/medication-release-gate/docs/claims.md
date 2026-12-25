# Claims

- "Code checks the model's note before showing it." | src/Explain.php:17 | read problem(); live note was accepted and labelled checked; local with no endpoint gave the template
- "The server refuses a blocked deploy." | src/App.php:80 | read route(): 409 on deploy when not passed; phpunit 6 tests passed
- "The same gate runs for the deploy call and for the command line." | bin/gate.php:7 | ran php bin/gate.php 4.2.1 and 4.2.0: BLOCKED, exit 1
- "New routing rules are judged by replaying orders." | src/Gate.php:30 | live and local: 35 of 336 orders change for 4.2.0, none for 4.2.1
- "The baseline rules in `releases/current` and the new ones each route 336 generated orders, and each difference counts." | src/Gate.php:41 | local gate output
- "The restore drill really deletes a database." | src/Drill.php:30 | live: 40 lost without journal, 0 with it

## Not run

- Docker image, Terraform, the k8s manifest and the pipeline workflow.

## Pictures

- pending

## Unsure

- none
