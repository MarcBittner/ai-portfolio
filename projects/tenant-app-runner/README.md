# tenant-app-runner

![Tenant app runner](docs/screenshot.png)

An AI app builder lets anyone put a full application into production in minutes. The platform then has to run code nobody reviewed next to thousands of other people's apps. This demo runs a few such generated apps beside a well-behaved shop, with and without per-tenant limits, and measures what the shop's customers feel.

**Live:** https://tenant-app-runner.demo.tanglement.ai · all apps and data are made up.

## Try this (about three minutes)

1. **Order report export.** Press "Deploy". The check points at the array that only grows, and a model proposes limits. Press "Run the load test". With limits off, the leak crashes the shared process and the shop loses requests. With limits on, only the leaking app restarts.
2. **Product search.** One regular expression backtracks on a bad input. Shared, it freezes everyone. Limited, the request is killed at its time limit and the shop does not notice.
3. **Payment webhook.** A burst of traffic with heavy work per request. The rate limit turns the excess away before it costs anything.
4. **Ask for 4096 MB.** The plan ceiling wins and the page says so.
5. **Admin helper.** It tries to read the server's environment, so the deploy is refused and the code never runs.

The numbers on the page are measured on the server at the moment you press the button, so they move a little from run to run.

## Why it is built this way

- Limits are enforced by code outside the tenant's process. Nothing the app does can raise them.
- The model reads the code and suggests limits. It can only make the rule-based limits stricter, never looser, so a bad answer cannot hurt a neighbor. Without a model the demo works the same on rules alone.
- Visitors choose from fixed sample apps and cannot submit code.

## Run it locally

```bash
cd projects/tenant-app-runner
npm ci
npm test
npm run build && npm start      # http://localhost:8080
npm run eval                    # deploy-check regression set
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway to turn on model sizing.

## Technical details

- **Stack:** TypeScript, Node 22, Hono, React (bundled with esbuild). One container, 384 MB, no database.
- **Sandbox** (`src/runner.ts`): one child process per tenant with an empty environment and a V8 heap cap. The parent enforces a wall-clock limit per request (SIGKILL and restart), a concurrency cap with a bounded queue, a token-bucket rate limit, and a one-second pause after three kills in a row.
- **Limits off:** the same code in one shared process with a 160 MB heap and a 2 second client timeout.
- **Load run** (`src/load.ts`): open-loop traffic for 4 seconds per mode. Latency is counted from when a request was due, so a stalled process cannot hide its queue, and failed requests stay in the figures. One run at a time.
- **Deploy check** (`src/limits.ts`): pattern rules for module and environment access, ever-growing module state, nested-repeat regular expressions, endless loops and heavy fixed loops. It is a screen for obvious problems, not a security boundary. The regression set is hand-written and says nothing about unseen code.
- **What a real platform adds:** containers or microVMs with cgroup memory and CPU limits, network policy, per-tenant filesystems, and limits that hold across many hosts. A process is the smallest honest version of the idea.
