# Where the README sentences come from

- "Read the headline: 11 of 14 services in `customer` still run a vulnerable package." | tests/test_sample.py:28 | pytest; by hand: 14 services, minus audit-log and web-app (clear) and search-indexer (no record) is 11; read on the page at 1360 and 390 px
- "Git names the fixed digest, but the pods run the old one, because nobody synced." | src/fixreach/sample.py:95 | compared envs/customer/values.yaml with envs/customer/pods.json; clicked the row
- "It drops to 6 of 14." | tests/test_sample.py:36 | pytest; by hand: 2 pinned, 2 cached, 1 unsigned, 1 not synced; pressed in Chromium
- "You get three pull requests with diffs, five builds (two with `--no-cache`), then promotions and one sync, in order." | tests/test_sample.py:42 | pytest; pressed in Chromium after the usual fix: 3 + 5 + 16 = 24 steps, one of the 16 is a sync
- "The headline reads 0 of 14 and each row says **Nothing open**." | tests/test_sample.py:38 | pytest; pressed in Chromium and read the 14 rows
- "The gate refuses the unsigned image." | tests/test_engine.py:125 | pytest; pressed in Chromium, the page shows the refusal
- "Exposure is read from the running pods, not from git." | src/fixreach/engine.py:150 | tried to break it with a fixed digest in git and an old pod: still exposed (test_a_merged_digest_that_was_never_synced_is_still_exposed)
- "One old pod left in a rollout keeps the service exposed." | tests/test_engine.py:75 | pytest with two pods on two digests
- "`debver.py` handles epochs, revisions and `~`, so `3.0.9` sorts before `3.0.15`." | tests/test_parsing.py:7 | pytest on seven orderings worked out by hand; an odd epoch crashed it once and is now a test
- "The plan adds `--no-cache` only when that matters." | src/fixreach/engine.py:556 | pytest: of the five builds in the sample, only file-parser and report-builder carry the flag
- "Only the final stage ships." | src/fixreach/dockerfile.py:84 | pytest with a build stage that must be ignored and a parent stage that must count
- "Promotion moves one digest." | tests/test_engine.py:47 | pytest: the same digest in dev and customer
- "**Limits:** 200 files, 2,000,000 characters, 100 services, 600 image records, no YAML aliases." | src/fixreach/main.py:16 | pytest for characters and services; 99 services with 600 records and 402 advisories took 7.6 s to check and 10.8 s to plan in the container on half a CPU
