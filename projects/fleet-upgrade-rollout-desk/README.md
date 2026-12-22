# fleet-upgrade-rollout-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://fleet-upgrade-rollout-desk-demo.tanglement.dev

![fleet upgrade screen after the first rollout](docs/screenshot.png)

A platform team has to move 214 services to a new version of a shared library. Doing it by hand takes months, and letting agents push straight to production is not safe. Here agents write each change, checks prove it, the team that owns the service approves it, and it goes out to a little traffic first and rolls back on its own if errors rise. All services, teams and code are invented.

## Try it

1. Press **Reset fleet**, then **Run agents**. The tiles show 202 waiting for owner and 7 needing a person. The other 5 were already on the new version.
2. Leave the list on **every team** and press **Approve**, then **Roll out approved**. 190 go live and 12 roll back.
3. Click the top row, a rolled back service. The reason is a slow dependency and a default timeout that the new version shortened, which no compiler can see. Press **Let the agent repair it**, then **Approve this change**, then **Roll out approved**. It goes live.
4. In the **Services** list choose **needs a person**, click a row and press **Ask a model for a fix**. The answer goes through the same checks. It is either sent to the owner or rejected with a reason.
5. Under **Try to misuse the agent's token**, press each button. Every attempt is refused and written to the activity log.

## Why it is built this way

- The check is a real type check of each rewritten file against the new library, so a change that does not compile can never reach an owner.
- Compiling is not enough, so every release is staged at 5, 25 and 100 percent with an error limit. The timeout used is read from the compiled code, not typed into the test data.
- The agent's token names the person it works for, one repository and five minutes. It can open a change but cannot approve one, and a deploy token exists only after a person approves.
- Common changes are made by a fixed rewrite rule, so they repeat exactly. A model is asked only about the cases the rule cannot do, and its answer gets no extra trust.

## Technical details

- Go 1.22, standard library only: `go/parser` and `go/types` for the rewrite and checks, `net/http` for the API, one embedded HTML page.
- Tokens are HMAC signed and follow the delegation claims of OAuth token exchange (RFC 8693).
- State is in memory, shared by visitors, and cleared by Reset fleet or a restart.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, those cases stay with the owning team.
- Tests cover the whole campaign, context threading, rejected bad fixes, token refusals and the HTTP routes.
- Not included: real repositories or pull requests, real traffic (latency is simulated), sign-in, or storage.

With Go 1.22 installed, this runs it on http://localhost:8080:

```sh
go run .
```
