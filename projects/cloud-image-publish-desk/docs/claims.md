# README claims

- "Promotion is refused while a target is untested or failed." | src/imagedesk/desk.py:92 | pressed Promote with one failed target on the live demo: refused; test suite covers the untested case
- "The limit: the publish step does not test again, so a mirror that breaks after the test run does not stop it." | src/imagedesk/desk.py:98 | ran tests, broke aws/us-east-1, promoted: that target was published
- "A mirror page alert needs two time windows." | src/imagedesk/slo.py:47 | test_burn_rate_needs_both_windows passed
- "The limit: on screen, the publication alert gives both windows the current share of held targets." | src/imagedesk/desk.py:162 | read publish_ratios
- "The mirror check works on real mirror files." | src/imagedesk/mirrorcheck.py:19 | ran it on deb.debian.org sid: ok True, hash ok, exit 0
- "Fleet: nine mirrors in four clouds, each tested on two processor types, from fleet.json." | src/imagedesk/fleet.json:6 | counted 9 mirrors and 2 arches; 18 targets on the live page
- "You see 17 passed and 1 failed." | src/imagedesk/desk.py:82 | pressed Run tests on the live demo: 17 passed, 1 failed
- "17 targets are published and 1 is held." | src/imagedesk/desk.py:98 | live page: 17 published, 1 held

## Not run

- `cd projects/cloud-image-publish-desk` was not typed as such; the other commands were run in that folder.
- `terraform validate` or apply: the README makes no claim that they pass.

## Pictures

Pending. Not taken in this batch.

## Unsure

Nothing.
