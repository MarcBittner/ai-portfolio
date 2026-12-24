# Claims behind the README

Numbers not found literally in the code, tests or data:

- 17 | src/Preflight.Api/Seed.cs, count of `Add` calls; read from the running app

Counted in the running app: 12, then 5, then 3 devices would fail. Six stores and three tickets are in Seed.cs.

## Not run

Every Try it step was done on the live address, and every command under Run it was run (the server on another port), with .NET SDK 8.0.428.

- The "no rule fits" diagnosis was read in src/Preflight.Api/Diagnosis.cs. No sample ticket reaches it.

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 1, after.webp after step 5.

## Unsure

Nothing.
