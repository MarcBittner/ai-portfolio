# tenant-app-runner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://tenant-app-runner-demo.tanglement.dev

![main screen](docs/screenshot.png)

A company that hosts apps written by AI has to run code nobody has reviewed next to other customers' apps. One bad app can slow down or crash its neighbors. This demo runs such an app beside a normal online shop, once without limits and once with them, and shows how many of the shop's customers were turned away. The shop, the apps and all data are invented.

## Try it

1. Keep "Order report export" selected and press "Deploy". The page points at line 1, a list that only grows, and fills in four limits.
2. Press "Run the load test". For about 10 seconds you see the shop's served and failed requests. Then one sentence says what the shop lost. Without limits, the leak crashes the process that both apps share. With limits, only the leaking app restarts and the shop loses none.
3. Select "Product search", press "Deploy", then "Run the load test". Without limits, one slow text check freezes the shop too, and it loses most of its requests. With limits, the app is stopped each time it reaches its time limit, and the shop loses none.
4. Type `4096` in "Memory (MB)", empty "Time per request (ms)", type `-3` in "Requests at once" and press "Run the load test". Below the results, three sentences say what was over the maximum, empty, or below the minimum, and which value was used.
5. Select "Admin helper" and press "Deploy". It tries to read the server's settings, so you see "Deploy refused" with the lines that caused it. The code never runs.

The numbers are measured when you press the button, so they change a little from run to run. "Reset sample data" clears your results.

## Why it is built this way

- **Limits are enforced from outside the app's process.** Nothing the app does can raise them.
- **The AI model can only make limits stricter.** A bad answer cannot hurt a neighbor. It also cannot set the request rate below the app's normal traffic, unless heavy traffic is the problem, because that would turn away the app's own users. The page lists what the model changed.
- **Load tests run one at a time.** Two at once would spoil each other's measurements. A second visitor waits in a short queue and starts automatically.
- **Visitors pick from fixed apps and cannot send code.** The deploy check looks for known patterns. It is not a security boundary.

## Technical details

- **Stack:** TypeScript, Node 22, Hono and React in one container. No database. It is sized for 256 MB of memory.
- **Sandbox** (`src/runner.ts`): each app gets its own child process with an empty environment and a heap limit. The parent process enforces the time limit, the number of requests at once and the request rate. It pauses an app for one second after three stops in a row.
- **Without limits:** both apps share one process with a 128 MB heap. A request fails after 2 seconds.
- **Load test** (`src/load.ts`): 4 seconds of steady traffic each way. Waiting time counts from when a request was due, so a frozen process cannot hide its queue. Failed requests stay in the figures.
- **Visitors** (`src/visitors.ts`): each browser gets its own results through a cookie. They are kept in memory for up to 300 visitors, and idle ones are dropped first. A restart clears them.
- **AI model** (`src/llm.ts`): set `LLM_GATEWAY_URL` to an OpenAI-compatible service to turn it on. Without it, or when it fails, fixed rules choose the limits.
- **Tests cover:** the limits and their messages, what the model may change, crash and recovery, the queue, separate visitors, reset, and the state after a restart. `npm run eval` checks the deploy check against hand-written snippets, which says nothing about code it has not seen.
- **Not included:** containers or microVMs per app, network rules, separate file systems, and limits across many servers. Real hosting needs all of these.

Run it, then open http://localhost:8080:

```bash
npm ci && npm run build && npm start
```
