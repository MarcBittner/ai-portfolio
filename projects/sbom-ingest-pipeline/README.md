# sbom-ingest-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://sbom-ingest-pipeline-demo.tanglement.dev

![exposure and ingest pipeline screen](docs/screenshot.png)

When a flaw is announced in a piece of open source code, a security team has to find every product that contains it, often several layers down. This demo takes in the parts lists that suppliers send (software bills of materials), keeps them in one inventory, and answers which products are exposed and how the flawed part got in. It also lists the AI models inside those products. All data is invented.

## Try it

1. Press **Reset sample data**. **Products** shows five products. **AI models inside products** shows two models, one in a weights format that can run code when loaded.
2. Press **Publish critical advisory for parsekit**. Four products are listed, each with the chain of dependencies that pulls `parsekit` in.
3. Press **Crash a worker mid-job**. The newest job stops half written, and a few seconds later reads *lease expired, taken over* and *published*, with no duplicate rows.
4. Press **Fail database writes**. The job retries twice and moves to *dead letter*. Press **Replay** on it and it is published.
5. Press **Send 500 SBOMs**. The pipeline counters move, and the line under them reports the components per second measured on this small instance.

## Why it is built this way

- The queue lives in MongoDB and a worker takes a job with one atomic update, so workers can be added without a broker and two never get the same job.
- A taken job is leased, not removed. A live worker renews the lease; a dead one does not, and another worker repeats the job. Every write is safe to repeat.
- Components are inserted in bulk on the first attempt. Only a repeated attempt pays for the slower overwrite.
- A product points at its newest upload only, so a late retry of an old file cannot bring back old data. A full queue answers 429 instead of growing without limit.

## Technical details

- TypeScript on Node 22, Fastify, the MongoDB driver, and a dependency-free TypeScript page.
- `POST /api/sboms` takes CycloneDX JSON or SPDX JSON. `GET /api/exposure?component=name` answers where a component ships. `GET /metrics` gives queue depth and stage times in Prometheus text format.
- One Docker image with its own MongoDB. The data is emptied on restart and visitors share it. Four workers run in the web process.
- Tests run against a real MongoDB in CI: parsing, duplicate uploads, two workers on one queue, crash takeover, retry and replay, out-of-order uploads, backpressure and the API.
- Not included: sign-in, separate tenants, a real advisory feed, XML formats. The advisories and versions are made up, and version comparison is numeric only.

```sh
docker build -t sbom-ingest-pipeline . && docker run -p 8080:8080 sbom-ingest-pipeline
```
