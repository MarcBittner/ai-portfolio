# Claims behind the README

- "A finding closes only with at least 15 characters of retest evidence, from a name other than the fixer's." | src/secdesk/rules.py:33 | live page: refused without evidence, then closed; local API: the fixer's name in lower case was accepted.
- "A new request is checked for contract scope, contracted hours and staff time." | src/secdesk/rules.py:89 | live page and local API: scope and funding gaps; commit with gaps answered 409.
- "An exception needs an approver, a reason and an end date within 365 days." | src/secdesk/rules.py:43 | local API: 365 days accepted, 366 days and today refused.
- "Code writes the counts in the report." | src/secdesk/report.py:74 | tests/test_desk.py test_model_summary_is_checked; live report showed a draft replaced for leaving out RB-101.

## Not run
- The Docker image was not built; the README does not use it.

## Pictures
pending (docs/main.webp and docs/after.webp are added by a script).

## Unsure
- none
