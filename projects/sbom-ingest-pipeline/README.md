# SBOM ingest pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sbom-ingest-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

When a flaw is announced in a piece of shared code, a security team has to find every product
that contains it, often several layers down. This app reads the parts lists that suppliers send,
called software bills of materials, and shows which products are exposed and how the part got in.

**Live demo: [sbom-ingest-pipeline-demo.tanglement.dev](https://sbom-ingest-pipeline-demo.tanglement.dev)**

The products, suppliers and advisories are invented. Visitors share one set of data.

![Affected products with the chain that pulls the flawed part in](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sbom-ingest-pipeline/docs/main.webp)

## Try it

1. Press **Reset sample data**. Five products appear, and two AI models are listed, one in a weights format that can run code when loaded.
2. Press **Publish critical advisory for parsekit**. Four products are listed, each with the chain of dependencies that pulls parsekit in.
3. Press **Crash a worker mid-job**. The newest job stops half written. After a few seconds its lease expires, a worker takes it again and publishes it.
4. Press **Fail database writes**. The job is tried three times and moves to dead letter. Press **Replay** and it is published.
5. Press **Send 500 SBOMs**. The counters move, and a line reports the components per second on this instance.

## What it does

| Part | What it does |
|---|---|
| Advisories | For each, the affected components and a chain where the file's `DEPENDS_ON` or `dependsOn` links reach the part, first six shown |
| Ingest pipeline | Queue counters, write times, fault buttons and the latest jobs other than load tests |
| Products | The latest published upload of each product, load test ones left out, with format, component count and open advisories |
| AI models | Models that CycloneDX files declare in current products, with supplier, license and weights format |

## Why it is built this way

- **One database update claims a job.** A worker takes the oldest job that is ready to run in a single step, so two workers do not claim it at once. The limit: a worker that stalls past its 4 second lease can be working beside its replacement.
- **A dead worker's job is taken over.** A live worker renews its lease, and an expired lease lets the job be taken again. The limit: a job that kills its worker each time is taken again with no cap.
- **Errors are retried, then parked.** A write error is retried with growing waits, up to three attempts in all, takeovers included. A document that fails the parser's own checks goes to dead letter at once.
- **A late finish does not restore old data.** A product is replaced only by an upload that arrived later. The limit: order means arrival, not the version number.
- **A full queue turns new uploads away.** A new document gets 429 when 200 jobs are waiting or running. The limit: uploads arriving together can push it past that.

![The job history after a worker crash and a parked job](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sbom-ingest-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Fastify API]
  U[SBOM upload] --> A
  A --> Q[(Job queue in MongoDB)]
  W[Four workers] --> Q
  W --> I[(Components and products)]
  A --> I
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript |
| API | Fastify on Node 22 |
| Database | MongoDB, official driver |
| Page | TypeScript with no framework |
| Tests | Node test runner |

## Run it

Needs Node 22 and a MongoDB server. Starting the app deletes the jobs, components, products and advisories in the `sbom` database. The tests use `sbom_test`.

```sh
export MONGO_URL=mongodb://127.0.0.1:27017
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Input:** `POST /api/sboms` takes CycloneDX JSON or SPDX JSON, up to 1 MB and 5000 components. The same bytes are not queued again while the first job's record is kept.
- **Queries:** `GET /api/exposure?component=name` lists up to 50 places a component ships, any version. `GET /metrics` gives queue depth and stage times as text.
- **Versions:** an advisory compares version numbers only, part by part.
- **Data:** the raw document is cleared once a job is published. Four workers run in the web process.
- **Tests:** parsing, duplicate uploads, two workers on one queue, crash takeover, retry and replay, late uploads, a full queue and the API, against a real MongoDB.
- **Not included:** sign-in, separate tenants, a real advisory feed and XML formats.
