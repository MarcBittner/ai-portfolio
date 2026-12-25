# Claims

- "**Page faults come from what the server sends.**" | plugin/audit.php:20 | read; live: the same page changed from faulty to Ready after each fix
- "**A fix is followed by a new crawl.**" | plugin/api.php:85 | live: pressed all fix buttons one at a time, counts fell after each
- "**Search and answer crawlers must be let in.**" | plugin/audit.php:68 | live: approval with CCBot still blocked; refused while two answer bots were blocked
- "**The canonical address must be the public one.**" | plugin/rules.php:106 | live: the guide page tag pointed at the staging host and was listed
- "The status reads "Not ready: 11 faults", and the cards show 7 of 8 old addresses at risk." | plugin/data.php:64 | live walk showed exactly this
- "A 14 day log for 7 crawlers, with an allow or block button for each" | plugin/data.php:5 | live table listed seven crawlers
- "The WordPress log-in and admin pages are refused by the web server." | docker/apache.conf:20 | read; tests/e2e.py expects 403 for the log-in page

## Not run

- `docker build` and `docker run`: no image builds on this machine. The unit tests were run with `php tests/rules_test.php`, and the Try it steps on the live address.

## Pictures

- pending

## Unsure

- The "try again" message after a long wait is from reading the lock, not from a run.
