# Claims checked

- "No transcript repeats between splits." | src/releasegate/data.py:`_split` | pytest test_splits_share_no_transcript
- "the three votes are simulated by flipping the intended label" | src/releasegate/data.py:`_case` | read
- "1,500 training, 600 benchmark, 400 live-sample and 800 second-round transcripts" | src/releasegate/data.py:`build` | read
- "An interval that includes zero reads HOLD" | src/releasegate/evaluate.py:`decide` | read; an interval below zero is BLOCKED, pytest test_speaker_aware_model_alone_is_blocked_as_worse
- "It applies to segments with at least 25 risk transcripts and a fall above 5 points." | src/releasegate/evaluate.py:`decide` | read
