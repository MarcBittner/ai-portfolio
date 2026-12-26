# Claims and where they are proven

- "The page opens on **Do not release**: the notebook says +$45,778, the live port earns +$3,219." | engine/src/desk.rs:96 | opened the page; `tests/golden/prototype.csv` sums to 45,778
- "Both sides now earn +$5,816 and agree on each bar." | engine/tests/rules.rs:127 | pressed Correct all; `tests/golden/corrected.csv` sums to 5,816
- "50 later decisions come out wrong, and a short position stays open unknown to the engine." | engine/src/drill.rs:71 | pressed Stop and restart on the opening settings after Correct all
- "In the first row press **Show a case**. The notebook went long on a headline that arrived 3 minutes after the decision." | web/src/view.ts:167 | pressed it: KELP on 9 March, decided 04:30, received 04:33; 100,000 x (3.95138 / 3.927362 - 1) - 50 = 562
- "The verdict becomes **Hold**: the signal pays only up to 4 minutes more delay." | engine/src/desk.rs:154 | read the replay at each delay: +$192 at 4 minutes, a loss of $2,040 at 5
- "The release check stops the engine at 24 times across the run." | engine/src/desk.rs:158 | with snapshots 24 of 24 recover, starting empty 0 of 24
- "**Limits:** the page takes up to 60,000 bars and 20,000 headline rows." | engine/tests/rules.rs:262 | loaded files of that size in Chromium; the result came in under a second
