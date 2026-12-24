# Claims behind the README

Numbers not found literally in the code, tests or data:

- 17 | src/Preflight.Api/Seed.cs, count of `Add` calls; read from the running app

Counted in the running app: 12, then 5, then 3 devices would fail. Six stores and three tickets are in Seed.cs.

## Corrected sentences

- "with a button for each service upgrade and missing setting. Low disk space and an old Windows build have none" | src/Preflight.Api/wwwroot/index.html:75-90 | read in the code; with all buttons pressed on the live page three devices still fail, for those two reasons
- "The device counts as at risk but still goes into the rollout plan, and the plan does not mark it." | src/Preflight.Api/Rules.cs:25, 55 | on the live address 102-REG1, 103-KIOSK1 and 105-KDS1 are at risk and are listed in the fleet wave by name only
- "A Windows build below the release's minimum does hold the device back." | src/Preflight.Api/Rules.cs:21 | on the live address 103-REG1 is held back for build 17763

## Not run

Every Try it step was done on the live address, and every command under Run it was run (the server on another port), with .NET SDK 8.0.428.

- The "no rule fits" diagnosis was read in src/Preflight.Api/Diagnosis.cs. No sample ticket reaches it.

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 1, after.webp after step 5.

## Unsure

Nothing.
