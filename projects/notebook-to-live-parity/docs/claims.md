# Claims and where they are proven

- "The page opens on **Do not release**: the notebook says +$45,778, the live port earns +$3,219." | engine/src/desk.rs:131 | opened the page; `tests/golden/prototype.csv` sums to 45,778
- "Both sides now earn +$5,816 and agree on each bar." | engine/tests/rules.rs:145 | pressed Correct all; `tests/golden/corrected.csv` sums to 5,816
- "50 later decisions come out wrong, and a short position stays open unknown to the engine." | engine/src/drill.rs:71 | pressed Stop and restart on the opening settings after Correct all
