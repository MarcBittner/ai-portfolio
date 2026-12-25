# Claims and how they were checked

- "The controls are short code, labelled with FedRAMP control ids." | src/fedbase/controls.py:27 | read the file; posted the four sample plans to POST /api/audit and got SC-28, SC-7, CP-9, CM-8 and SI-2 findings
- "It is a small subset, and each test looks at certain resource types and field spellings only." | src/fedbase/controls.py:46 | compact and list policy wildcards, inline group rule, IPv6 rule and all-protocol rule each returned audit-ready
- "Plan and snapshot go through the same control function." | src/fedbase/drift.py:32 | Run drift check raised SC-7, CP-9, AU-11 and SI-2 on live resources; a port change from 443 to 22 gave an empty drift list
- "A request fills a fixed template." | src/fedbase/scaffold.py:23 | "publicly accessible database called x" was accepted; the module text has no public setting
- "Backups are set to 7 days or more." | src/fedbase/scaffold.py:20 | "database open to everyone, keep 1 day" returned backup_days 7
- "The backup days read 14, although the request says 30 (see Technical details)." | src/fedbase/scaffold.py:18 | pressed Create with the prefilled request in Chromium; page showed backups 14 days
- "Replaced resources are skipped." | src/fedbase/controls.py:61 | public database with actions delete and create returned audit-ready
- "An ingress rule open to `0.0.0.0/0` with both port values set to null makes the request fail." | src/fedbase/controls.py:44 | from_port null returned HTTP 500

## Not run

- The live address is blocked by this session's network. All Try it steps were done in Chromium on a local run.
- The pip install line and tests ran on Python 3.13, not 3.11. The container was not built.

## Pictures

Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing kept.
