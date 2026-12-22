# leave-squad-sprint-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://leave-squad-sprint-desk-demo.tanglement.dev

![sprint desk screen](docs/screenshot.png)

For the manager of a small team that builds leave and accommodation software. It shows what will miss the sprint and why, whether a design keeps past leave decisions intact, and whether each engineer has work that helps them grow. All the data is invented, including the state leave rule.

## Try it
1. The banner reads **17 of 28 open points will miss the sprint. 2 stories are blocked.**
2. Press **Get the product decision** on LV-205. The banner drops to 15, and LV-206 is now at risk because the same person cannot finish both.
3. Under *Team*, press **Give LV-208 to Luis**. His goal is covered and the banner drops to 13.
4. Press **Publish CertificationReminderSent instead**. The screen says no story writes into another domain.
5. Press **Replay: overwrite the rule** and see 3 past decisions change. Press **Replay: effective-dated versions** and see every decision reproduced.

**Draft the update with AI** writes a note for Product. **Reset sample data** starts over.

## Why it is built this way
- The forecast is plain arithmetic on time left, owner and blockers, so a manager can check every number.
- Each domain may write only its own tables. A story that writes elsewhere is shown before it is built, with an event as the way out.
- A rule change is proved by replaying past cases. A design that would rewrite history fails on screen instead of in an audit.
- A language model may draft the update, but code checks it: every at-risk story named, no unknown story, no "on track" while work is at risk. A draft that fails is replaced by a plain template, and the screen says why.

## Technical details
- C# on .NET 8 (ASP.NET Core minimal API), React 18 and TypeScript built with Vite, one Docker image.
- State is in memory and shared by all visitors. A restart resets it.
- Tests: xUnit for the forecast, boundary check, replay, draft check and API; Vitest for the banner text.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, a database, a real issue tracker, and any real leave law.

```sh
docker build -t leave-squad-sprint-desk . && docker run -p 8080:8080 leave-squad-sprint-desk
```
