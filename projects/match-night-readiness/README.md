# match-night-readiness

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://match-night-readiness-demo.tanglement.dev

![the load test reading ready for the final, above the first proposed change](docs/screenshot.png)

A live sports streaming service gets one chance at a championship final. The team has to know the platform will hold, stop a bad change before it ships, and fix problems quickly while the game is on. This demo does all three for changes made by engineers and by AI agents. The match, services and numbers are invented.

## Try it

The first load can take a minute if the app has been idle.

1. Press **Reset**, then **Run load test**. It reads **Not ready for the final**: the playback manifest and entitlements services are over their limit.
2. Press **Run checks on C-1** (an agent removing replicas to save money) and **Run checks on C-4** (an agent asking for admin rights). Both read **Blocked**, and the failed check says why.
3. Press **Run checks on C-5**, then **Ship C-5**, then **Run load test**. It reads **Ready for the final**.
4. Press **Start the match**, then **Let the agent act** until it asks for a rollback (five presses). It adds replicas and changes the cache time on its own.
5. Press **Let the agent try it alone** and **Ask for a shell command**. The tool log shows both refused. Press **Approve rollback**. It reads **All three incidents handled**.

## Why it is built this way

- Fixed rules decide whether a change ships, not a model. The same change gets the same answer every time, and the reason is printed. The cost is that a new kind of risk needs a new rule written.
- A change is blocked only if it makes a full service fuller. Otherwise a platform that is already short of room could not ship anything unrelated, including the fix.
- The agent can only call three tools, and each checks its own limits. Guarding the tools holds however the caller behaves, so a model could replace the rule planner without new permissions.
- Scaling and cache changes run on their own because they are easy to undo. A rollback changes what customers are running, so a person approves it.

## Technical details

- TypeScript on Node 22, standard library HTTP server, plain TypeScript in the browser. No runtime dependencies.
- `src/loadtest.ts` is a queueing approximation of each service, not a real load run. **View as a k6 script** writes the same ramp and thresholds as a k6 script to run against real endpoints.
- `src/checks.ts` holds the five change checks, `src/night.ts` the incidents, the planner and the tool limits.
- Tests (`node --test`) cover each blocked change, the cost ceiling, refused tool calls and a full match night.
- Not included: a language model, real infrastructure, sign-in. State is held in memory, shared by all visitors, and lost on restart.

```sh
docker build -t match-night-readiness . && docker run -p 8080:8080 match-night-readiness
```
