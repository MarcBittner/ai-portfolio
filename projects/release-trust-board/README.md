# release-trust-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://release-trust-board-demo.tanglement.dev

![release trust board](docs/screenshot.png)

A software team serves utilities, tower operators and fiber builders. A bad release can leave crews without work orders or an outage ticket without a crew. This board answers one question for each release: can it go out? It checks the uptime budget, what is in the build, and what the AI agent is allowed to do, and names the customers affected. All data is invented.

## Try it

1. Press **Site and asset register 8.3.0**. It is on **Hold**: it was built on a laptop and carries a critical vulnerability 12 days past its fix deadline.
2. Press **Rebuild on the trusted builder**, then **Upgrade to 2.3.4**. The decision turns to **Ship**.
3. Press **Change the file after it was built**. The release is held again, and no exception is offered.
4. Press **AI site assistant 1.9.0**. A tool description changed after review, a write tool needs no approval and a key lasts a year. Press **Pin to the reviewed version**, **Require human approval** and **Issue a 1 day token**.
5. Press **Outage dispatch API 2.7.0**. Under **Feature releases are frozen for this service**, fill **Approver** and **Reason** (10 characters or more) and press **Record exception**. The decision becomes **Small group first**, and the release record shows the exception and its end date.

## Why it is built this way

- The error budget decides the freeze. A spent budget holds feature releases and lets a reliability fix go to a small group, so the uptime promise changes what engineers do.
- A file that fails its signature, digest or builder check cannot be excepted. Nobody can sign off a file whose origin is unknown.
- Tool descriptions are fingerprinted when security reviews them. An agent reads those words as instructions, so a changed sentence is a changed release.
- An exception needs a name, a reason and an end date of 30 days at most. A released-anyway decision stays visible and runs out.

## Technical details

- Go 1.22, standard library only. A JSON API (`GET /api/releases`, `POST /api/evaluate`) and a plain HTML, CSS and JavaScript page, all in one binary.
- The service signs a build statement with Ed25519 and verifies the signature, the SHA-256 digest of the artifact and the builder on every evaluation.
- The server keeps no state. The page sends the fixes and exceptions you chose with each request, so a reload starts over.
- Tests cover the four starting decisions, the budget arithmetic, forged signatures, changed files, each fix, exception limits and the HTTP routes.
- Not included: a real CI system, package scanner or tool server. The releases, vulnerability ids and the signing key (new at each start) are sample stand-ins. No sign-in, no stored audit log.

```sh
docker build -t release-trust-board . && docker run -p 8080:8080 release-trust-board
```
