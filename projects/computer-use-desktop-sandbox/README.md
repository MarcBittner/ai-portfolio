# computer-use-desktop-sandbox

A cloud desktop for an AI agent to work on, and the agent loop that drives it. The agent sees the screen, clicks, types and runs shell commands. A human can watch and take the controls at any moment. When the app it works on changes, the agent repairs its own recipe and says what it fixed.

The desktop is a deterministic model, not a real VM: one browser app ("LedgerDesk"), one terminal and a small filesystem. That keeps the demo free, instant and reproducible, and it makes the interesting part testable: how an agent behaves when the screen changes under it.

**Live demo:** see the link in the [portfolio](../../README.md). The free host sleeps when idle; the first load can take a minute.

## Try it in three minutes

1. Open the page. Press **1. Run a goal from scratch**. The agent plans, perceives the screen before each click, signs in, downloads a report and files it from the terminal. The step log shows each action and its check.
2. Press **2. Change the app, replay the recipe**. The app now hides *Export report* behind a *More actions* menu. The agent replays its recorded clicks, notices they missed, perceives again, opens the menu and finds the control. The repair is logged.
3. Press **3. Take over mid-run**. The agent stops, a human holds the screen, and agent input is refused with an HTTP 409. Click the screenshot or type as the human, then press **Resume agent**; it re-perceives and finishes.
4. Open the **Eval** tab: 3 goals on 4 app versions, four ways of operating, with the numbers.
5. Switch the screen to **persistent**, run a goal, press **Restart screen**, run again: the login survived, so the second run skips sign-in. A **disposable** screen comes back clean.

## Why it is built this way

- **Code decides, the model proposes.** Every step carries an expectation (the page changed, the field holds the text, the file exists). The loop checks it; a model's say-so is never the verdict.
- **Three ways to find a control, cheapest first:** replay the recorded coordinates; ground by the accessibility-tree name; heal by meaning (a synonym match, or opening a collapsed menu). Each fallback is logged as a repair.
- **Repeat runs get cheaper.** A successful run is cached as a recipe. Replaying it makes no planning call and no perception calls, as long as the screen still matches.
- **Honest model labels.** The rule planner is the default and works offline. If you tick *plan with free LLM*, the plan comes from the shared LLM gateway, the UI shows which tier answered, and the plan is validated before anything runs. If the gateway is down or the plan is invalid, the rule planner takes over and the log says so.
- **One surface, three ways in:** the REST API, a TypeScript SDK and an MCP server all drive the same screens.

## Run it locally

```bash
cd projects/computer-use-desktop-sandbox
./run.sh setup
./run.sh serve          # http://127.0.0.1:8030
./run.sh eval           # prints the eval table and the regression gate
./run.sh test
```

## Technical details

**Stack.** Python 3.11, FastAPI, a single static page; SQLite for persistent screens; TypeScript SDK with no runtime dependencies. One container, no GPU, a few tens of MB of memory.

**Modules** (`src/desktop_sandbox/`)

| File | Role |
|---|---|
| `world.py` | The simulated desktop: accessibility tree per app version, hit testing, click/type actions, a dict-backed shell (`ls mkdir mv cp wc cat head pwd`; anything else is refused), SVG screenshot. |
| `agent.py` | Rule planner, LLM plan validator, grounding and healing, the step-wise `Run`. |
| `service.py` | Screens, runs, plan cache, takeover/resume, power-cycle semantics, SQLite mirror for persistent screens. |
| `eval.py` | The reproducible eval and its regression gate. |
| `api.py` | REST, the `/mcp` endpoint, UI. |
| `sdk/ts/` | `ScreenClient` (REST) and `McpClient`, tests with `node:test`. |

**App versions.** `base`; `renamed` (labels and positions change: *Sign in* becomes *Log in*, *Export report* becomes *Download report*); `moved` (same labels, new positions); `menu` (*Export report* moves inside a *More actions* menu).

**Healing.** Exact name match first. Otherwise a semantic match over canonical tokens (`login/sign in`, `password/secret`, `export/download`) with a Jaccard score of at least 0.5 and a compatible role. If nothing matches and a collapsed popup exists, the agent opens it and perceives again. A step also stops the run if its expectation fails after the click.

**Takeover.** `POST /api/screens/{id}/takeover` makes the screen human-controlled: running agents pause, agent `act` calls return 409, and human input is accepted. `resume` returns control and forces a fresh perception before the next step.

**Persistence.** Persistent screens keep files, login and window state across `restart` and across a server restart (SQLite, `DESKTOP_DB`). Disposable screens return to the clean image on `restart`.

**Eval.** `./run.sh eval` is deterministic and offline. Result on the bundled target (passed of 12 cases):

| Mode | Passed |
|---|---|
| plan, exact names only | 6 / 12 |
| plan, with healing | 12 / 12 |
| replay recorded coordinates only | 3 / 12 |
| replay, verify, fall back and repair | 12 / 12 |

Repeat run on an unchanged layout: perception calls 14 to 0, planning calls 3 to 0. The test suite fails if any of these numbers moves.

**Limits.** The target is bundled and simulated: no real browser, X server or VM is started, and the agent reads the accessibility tree rather than pixels. The pixel path is coordinate replay with verification; the screenshot is an SVG rendering for humans. A real deployment swaps `world.py` for a VM behind the same `act`/`nodes` interface.

**API.** `POST /api/screens`, `GET /api/screens/{id}`, `/screenshot.svg`, `POST .../act`, `.../takeover`, `.../resume`, `.../restart`, `.../variant`; `POST /api/runs`, `POST /api/runs/{id}/step`; `GET /api/cache`, `GET /api/eval`; `POST /mcp` (JSON-RPC: `initialize`, `tools/list`, `tools/call`); `GET /health`.

**Deploy.** `Dockerfile` serves on `$PORT` with `GET /health`. Optional `LLM_GATEWAY_URL` points at the shared LLM gateway; without it the rule planner is used.
