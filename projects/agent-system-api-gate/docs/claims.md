# Claims in the README

- "On 1500 random policies, each for two builds, it agreed with checkpolicy 3.5 on which are refused and what the others allow." | tools/compare_with_checkpolicy.py:20 | python3 tools/compare_with_checkpolicy.py 1500 7 printed "1500 policies on 2 builds: 1564 refused, 1436 compiled, 0 judged differently"
- "The sample is 15 files." | src/main/resources/sample-index.txt:15 | counted the lines of the index
- "Do the same for the other four faults." | src/test/kotlin/apigate/GateTest.kt:25 | the sample gives five faults on a user build; pressed through all of them in Chromium
