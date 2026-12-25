# Claims

- "Accounts are linked by device and card, not by network." | src/Domain/Response.php:36 | chose the linked response in Chromium: 6 of 6, 0 genuine, though all logins accounts but none other share a network
- "The linked response starts at flagged accounts and follows shared devices and cards until no new account appears." | src/Domain/Response.php:31 | read the loop; logins goes from 4 flagged to 6 accounts
- "It misses a group in which no account is flagged." | src/Domain/Response.php:26 | the linked set starts from flagged accounts only
- "Each response shows both sides." | src/Domain/Response.php:41 | read the response table for all three attacks
- "A fix closes only when a replay passes." | src/Infrastructure/ApiController.php:105 | limit 10 refused with 409 and the reason shown; 3 and 5 did not pass; 4 closed
- "It must block at least 80% of the recorded attack events and no genuine ones." | src/Domain/Replay.php:37 | slider 3: 85% and 1 genuine, fails; 5: 75%, fails; 4: 80% and 0, passes
- "The risk level comes from fixed rules." | src/Domain/RiskRegister.php:19 | High, then Medium after the response, then Low after the fix
- "Low means the chosen response stops all the attackers and the weakness is closed, Medium means one of the two, High means neither." | src/Domain/RiskRegister.php:19 | same steps
- "Genuine members restricted by mistake do not raise the level." | src/Domain/RiskRegister.php:18 | blocking the network on the trials attack restricted five genuine members and showed Medium
- "It stops the five attackers and also restricts five genuine members: four on the school network and one on mobile." | src/Domain/Scenario.php:65 | read the table after choosing the network response
- "Storage: the newest 200 decisions are kept." | src/Infrastructure/Store.php:35 | read the DELETE after each insert
- "Three invented attacks: what each team holds, three responses to compare, and a limit to test" | src/Domain/Scenario.php:16 | opened each attack
- "six PHPUnit tests drive the API in PHP" | tests/DeskTest.php:28 | vendor/bin/phpunit: 6 tests, 20 assertions
- "Tests: six PHPUnit tests drive the API in PHP, with PHPStan at level 6, two Vitest tests and a type check for the page." | phpstan.neon:2 | phpstan: no errors; npm test: 2 passed; npm run typecheck passed
- "Needs Docker." | Dockerfile:18 | built and ran the image
- "The page is then at http://localhost:8080." | Dockerfile:24 | ran the image with the port mapped to 8741 and opened it

## Not run

- The live address is refused by this session's network. The Try it steps were clicked through with Playwright on the Docker image built here.
- `docker build` was run on a copy whose Dockerfile also installs this machine's proxy certificate, with host networking and proxy build arguments.
- `docker run` was run with the host port 8741.

## Pictures

Pending.

## Unsure

Nothing.
