# Claims, checked against the code

Each quoted sentence is followed by the place in the code and by what was run. "Local run" means the commands under Run it, in a clean copy.

- "Verdicts are calculated. Stop distance, false stops and field hours decide each one, and there is no field to type a status. The limit: a design that tills too slowly is still released. The page says it misses the acre target, but that does not change the verdict." | src/fieldqual/release.py:21 | Browser: verdicts change with the design. Break attempt: thermal set at 4 mph gives 15.9 acres an hour, target missed, and still "Release with operating limits"
- "Waiting for more frames has a price. At 8 mph, going from one frame to six cuts false stops and adds about 1.8 metres to the stop. Both are checked for each condition. The limit: the formula uses one braking rate for dry and wet ground alike." | src/fieldqual/model.py:58 | 8 mph, camera and radar, in residue: 1 frame 10.05 m and 4.1 false stops, 6 frames 11.84 m and 0.79. DECEL is one constant
- "Thin evidence holds a release. A condition with fewer than 40 field hours is not released, however good its margin. The limit: the hours belong to the condition and not to the design, so changing the sensors does not reset them." | src/fieldqual/release.py:33 | 306 designs (3 sensor sets, 17 speeds, 6 frame counts): night was operator-free in none. FIELD_HOURS is keyed by condition only
- "A field issue becomes a number and a test method. The next design is then measured against it. The limit: a failed field requirement is shown and listed in the plan, but it does not change the release decision." | src/fieldqual/issues.py:43 | Browser: FI-34 passes with 2.86 m, then fails with 0.06 m. Break attempt: with FI-34 failing, tall residue is still operator-free
- "Night stays Supervised only, because it has 18 field hours and needs 40." | src/fieldqual/model.py:34 | Browser: "only 18 field hours, needs 40"
- "Trade study: it tries speeds from 8 to 12 mph and one to six frames. Slower speeds are skipped, because they miss 30 acres an hour." | src/fieldqual/release.py:74 | Recorded the designs evaluated in one run: 8 to 12 mph in half steps, one to six frames. 7.5 mph gives 29.8 acres an hour and 8 mph gives 31.8
- "It prefers more released conditions, then more field issues passed, then the larger worst-case margin." | src/fieldqual/release.py:81 | Read in the code: the sort key has this order

## Not run

- The live address: the network of this session refuses the host. The Try it steps were done in Chromium against a local run.
- The container image: no container engine was running here. The README prints no container command.
- The badge and link addresses outside the repository were not opened, for the same network reason.

## Pictures

- `docs/main.webp`: pending
- `docs/after.webp`: pending

## Unsure

- That the live address serves this version of the code. It is taken from the old README.
