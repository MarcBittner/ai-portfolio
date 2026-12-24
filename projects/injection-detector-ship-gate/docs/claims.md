# Claims in the README and where they are backed

- "All prompts, scores, traffic and prices are invented." | scripts/make_sample.py:3 | Read the generator: prompts are built from the word lists in it, scores come from two classifiers it trains, and traffic and prices are the defaults in engine.py
- "The usual report gives the candidate +6.5 points of recall." | src/shipgate/engine.py:297 | Recounted from eval.csv in a separate script: 897 attacks, both models cut at 0.5, 93.5% against 100.0%
- "Measured fairly it is at -14.1 points." | src/shipgate/engine.py:301 | Separate script with its own similarity search and cuts: 516 near copies out, 15 of 1,961 calibration alerts allowed, 230 of 319 against 185 of 319 attacks caught
- "No family is marked Lost, and recall goes from 72.1% to 80.6%." | src/shipgate/engine.py:159 | Pressed the option in Chromium at 1360 and 390 px: two families Gained, four Held; 230 of 319 against 257 of 319
- "In the sample, even today's detector is not proven." | src/shipgate/engine.py:206 | Pressed Keep the current detector: 16 of 1,973 flagged is 0.81%, upper bound 1.23%, budget 1.01%
- "Attack prompts are never sent to it." | src/shipgate/memo.py:119 | The test captures the request body: it holds only the note; the note is built from figures and family names. Family names come from the reader's file, cut to 40 plain characters
- "It does not verify each sentence." | src/shipgate/memo.py:82 | Read the check: decision line, numbers, family names and a list of swap phrases only
- "Nothing is shared between visitors." | src/shipgate/main.py:45 | Judged an upload, then asked for the sample in another client: 5,100 sample rows came back; the only kept data is the sample itself. Visitors do share the machine's time
- "Three attacks are mislabelled on purpose." | scripts/make_sample.py:231 | Read the generator: it draws 3 Direct override rows and labels them benign
