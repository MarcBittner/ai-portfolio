# Traps, written down before the checker

Each one is a way an old version can go back in and be wrong, or be stopped by mistake.

| Trap | What the checker must do |
|---|---|
| The feed changes a unit (creatinine in micromol/L instead of mg/dL) | Stop: stored risks do not come out the same |
| A missing value arrives as 0 and is used instead of the usual middle value | Stop |
| The same column names arrive in another order | Stop the versions whose code reads by position |
| A code list is renumbered | Stop the pieces that still use the old list |
| An age group boundary moves in newer feature code | Stop |
| A newer library loads an old model file with only a warning | Do not decide on the warning: record it and let the stored risks decide |
| The image was removed by the keep-the-last-ten rule | Stop, when the image has to go back too |
| The model file no longer matches the fingerprint in the registry | Stop |
| The approval has run out | Stop |
| A version is right for one of three hospitals only | Stop, and say which hospitals are wrong |
| A version was marked bad in an earlier incident | Stop |
| An input was renamed and is mapped back correctly | Allow |
| A fault touches only a rare lab value | Expected to be missed by a small stored set. Measure it, do not hide it |

When nothing passes, the answer is "no version". Never the least bad one.
