# Why did my build miss the cache?

A customer writes in: "I changed one line and the build took minutes again. Is your cache broken?" Answering that
well is product work as much as infrastructure: find the exact line, say why in plain words, offer a change that
is known to help, and say so honestly when nothing should change.

**Live:** https://build-cache-miss-explainer.demo.tanglement.ai (invented customers, no sign-in)

## Try it (about 3 minutes)

1. **Every one-line change reinstalls all our packages** is already open. The cache breaks at `COPY . .`, so
   `npm ci` runs again. The fix copies the manifests first; the same commit is replayed to show the saving.
2. **Slow since we stamped the commit SHA**: a build arg declared near the top invalidates every `RUN` below it.
   The fix moves it next to the one step that needs it.
3. **A README typo triggers the full test step**: the fix is three lines of `.dockerignore`.
4. **Seconds on my laptop, minutes in CI**: the Dockerfile is not the problem, the empty runner is.
5. **Dependency bump**: no fix is offered, because the cache is doing its job. The reply says that.
6. Edit any Dockerfile or file list and press **Explain this build**. A typo such as `RNU` returns an error that
   names the line and what to do about it.

## The same thing from a terminal

```
$ python -m cachewhy Dockerfile --changed src/api/billing.ts
CACHED  line   1  FROM node:22-slim
CACHED  line   2  WORKDIR /app
MISS    line   3  COPY . .
MISS    line   4  RUN npm ci
...
```

It prints the reply and the diff after the table. `--arg NAME` marks a changed build arg, `--cold` an empty runner.

## Design decisions

- **Rules decide, the model only rewords.** Hit or miss, the cause and the fix come from code. A model draft that
  contains a number the analysis does not is thrown away.
- **A fix is shown only if replaying the commit gets faster.** Each candidate change is applied and simulated
  again; one that saves nothing is dropped.
- **"Working as intended" is an answer.** Support tools that always propose a change teach people to ignore them.

## Limits

This simulates Docker's layer cache; it does not run BuildKit. It covers `COPY`/`ADD` content, build args,
multi-stage copies, `.dockerignore` and cold runners, not cache mounts or heredocs. Step times are fixed sample
estimates.

## Run it

```
docker build -t build-cache-miss-explainer .
docker run -p 8080:8080 -e PORT=8080 build-cache-miss-explainer
# optional model: -e LLM_GATEWAY_URL=https://<gateway>
```

Without Docker: `pip install -e ".[dev]"`, then `uvicorn cachewhy.api:app` and `pytest -q`.

Python 3.11, FastAPI, one static page, no database. The logic is in `src/cachewhy/core.py`.
