# Claims

- "A model may reword the notice, and code checks the draft." | src/Infrastructure/Notice.php:57 | live: draft labelled "Worded by a language model, then checked by code"; phpunit testNoticeRefusesDraftsThatNameAReporter passed
- "It must hold the outcome phrase and "appeal", stay within 600 characters, not contain another member's handle, and avoid "reported you", "report from" and "police"." | src/Infrastructure/Notice.php:59 | read acceptable()
- "The system holds and a person decides." | src/Domain/Policy.php:23 | local overview: holds on 101 and 103, both mute or messaging
- "On its own it only mutes chat or turns off messaging." | src/Domain/Policy.php:23 | read AUTOMATIC
- "The server works out what a member can do." | src/Domain/Permissions.php:29 | live: rows changed after mute and reverse
- "Each audit entry carries a hash that covers the one before." | src/Infrastructure/Store.php:65 | phpunit testEditingTheLogBreaksTheChain passed
- "At 45% two genuine players are restricted by mistake." | src/Domain/Threshold.php:45 | live and local: wronglyRestricted 2 at 0.45, 4 missed at 0.8

- "Drag the slider to 80% and see what is missed." | src/Domain/Threshold.php:45 | live: at 80% harm missed 4

## Not run

- Docker image.

## Pictures

- pending

## Unsure

- none
