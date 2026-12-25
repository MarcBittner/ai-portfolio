# Claims checked for README.md

- "The pick is 40 shards, a merge every 2 minutes on XSMALL and a quarter of the debug logs kept." | src/gamecost/tuner.py:56 | pressed Replay and tune in a browser on a local server: that setting was shown
- "It is 66.4% cheaper, and freshness p95 is 8.4 minutes against a target of 15." | src/gamecost/replay.py:129 | same run: 66.4% cheaper, p95 3.7 to 8.4 min, SLO 15
- "A model's setting is used when it passes the replay." | src/gamecost/tuner.py:161 | stubbed llm.chat: a passing reply was chosen; a reply at minus 233% and one dropping events were replaced by the search
- "It must hold valid values, meet the completeness and freshness targets as rounded by the replay, and save at least 5%." | src/gamecost/replay.py:116 | bad proposals in the browser: dropped events, late data, zero shards were rejected
- "A roadmap note with a stray figure is dropped." | src/gamecost/narrate.py:40 | stubbed llm.chat: "saves 70%" gave the template
- "The limit: swapped figures, numbers as words, forms such as 3e2 and wrong wording can pass." | src/gamecost/narrate.py:42 | stubbed llm.chat: swapped dollar figures and "ninety percent" were kept
- "The tournament is part of the replayed day." | src/gamecost/pipelines.py:11 | browser: avg-shards rejected, 470,927,949 events dropped
- "Revenue pipelines refuse sampling." | src/gamecost/replay.py:49 | browser: the 25% sampling proposal on AD_REVENUE_EVENTS was rejected
- "On `GAMEPLAY_EVENTS`, sampled logs do not count as lost, even if none are kept." | src/gamecost/replay.py:70 | verify() with debug_keep 0.0: accepted, completeness 1.0
- "An on-demand stream drops none." | src/gamecost/replay.py:72 | read of the on_demand branch: dropped is 0.0

## Not run

- The live address: this session's network refuses it, so the Try it steps were run on a local server from the same source.
- A real model gateway: the model path was run with llm.chat replaced by fixed replies.

## Pictures

Already in docs/ when this README was written; not taken in this run.

## Unsure

none
