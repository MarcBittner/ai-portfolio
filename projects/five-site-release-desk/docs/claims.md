# Claims

- "It reads a sample lock, not the lock that builds this app." | data/releases.php:3 | tests/checks_test.php
- "They read sample content and store nothing, so visitors cannot affect each other." | web/app/plugins/release-desk/src/Desk.php:28 | tests/e2e.py; check and release call no write function
