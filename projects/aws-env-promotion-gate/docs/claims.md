# What backs the README

Each line: the sentence, where the code is, what was run.

- "A change is checked once per environment." | src/envgate/gate.py:44 | pytest test_production_only_rules_read_each_environment; set multi_az to false: found for prod only, and the whole change was blocked
- "Losing data blocks a change by itself." | src/envgate/gate.py:52 | browser walk with the rename; changed `username`: it passed, so the limit is stated
- "The server runs the checks again on each deploy." | src/envgate/gate.py:65 | sent a bad change straight to the deploy route: refused; sent a false list of finished environments: accepted, so the limit is stated
- "A fix is a plain edit you can read." | src/envgate/rules.py:114 | browser walk of both fixes; an `aws_security_group_rule` open to the internet was not found, so the limit is stated

## Not run

- The live address: the network of the machine that wrote this refuses it. The steps were walked on a local server.
- `deploy/github-actions.yml`: it is an example and was only read.

## Pictures

- docs/main.webp and docs/after.webp are pending. They come from a script later.

## Unsure

- Nothing open.
