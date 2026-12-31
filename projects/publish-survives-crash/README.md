# publish-survives-crash

Publish a new version of a small app in five steps (build, change the database, preview, check, switch), kill the publishing process
during any of them, and it goes on at the same step with nothing done twice.

Stack: TypeScript, Temporal (TypeScript SDK and the CLI's development server), Postgres with Drizzle, Hono, React, Tailwind, one container.

- `src/worker/workflow.ts` the five steps; `src/worker/activities.ts` each one, safe to run again.
- `src/server/publisher.ts` one worker process per visitor on its own task queue; the step list is read from Temporal.
- `src/server/main.ts` the API and the router that serves the live and preview versions.

## Run

    docker build -t publish-demo .
    docker run --init --rm --memory 768m -p 127.0.0.1:8080:8080 publish-demo

## Kill test

Against a running demo: `BASE=http://127.0.0.1:8080 npm test`. It kills the worker in each of the five steps, after the step's work is done
and before Temporal hears of it, and compares the end state (bundle hash, migration rows, switches, orders) with an undisturbed run.

## Limits

One machine and Temporal's development server; everything is lost on restart. At most 3 publish at once; a visitor's data is removed after
15 minutes. The two app versions are ours: no code from a visitor runs. Only additive database changes are handled.
