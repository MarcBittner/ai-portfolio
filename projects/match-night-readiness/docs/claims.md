# Claims

- "Fixed rules decide whether a change ships, not a model." | src/checks.ts:86 | Run checks on C-1 and C-4 on the live demo
- "Limit: the permission check looks only for a star, and a new kind of risk needs a new rule." | src/checks.ts:55 | read the filter on permissions
- "The room check ignores a service that is no worse." | src/checks.ts:51 | C-4 passes room at forecast peak while two services are over the limit
- "It fails a change only if a service ends over 80% full and fuller than before." | src/checks.ts:51 | read; C-1 failed at 200% on the live demo
- "The other four checks still apply." | src/checks.ts:86 | C-4 blocked by least privilege
- "The agent works through three tools with limits." | src/night.ts:17 | npm test, "tools refuse anything outside their limits"
- "A rollback waits for a person." | src/night.ts:102 | pressed Let the agent try it alone: refused
- "Limit: there is no sign-in, so any visitor can approve." | src/app.ts:72 | read the server: no authentication on /api/approve
- "Estimates each service at five crowd sizes" | src/loadtest.ts:32 | Run load test showed five ramp entries
- "Runs five checks on five sample changes" | src/checks.ts:22 | Run checks on C-1 showed five lines
- "Breaks three things in turn" | src/night.ts:23 | walked the night on the live demo
- "**Let the agent act** five times" | src/night.ts:57 | five presses on the live demo, then the rollback prompt

## Not run

- Run it: `git clone` was not run; a copy of the folder was used.
- Try it: all five steps were done on the live address with a headless browser.

## Pictures

Pending.

## Unsure

Nothing.
