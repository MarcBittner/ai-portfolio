# drone-software-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drone-software-release-desk-demo.tanglement.dev

![fleet screen during a staged rollout](docs/screenshot.png)

A team that builds drones has new flight software and a fleet that is partly flying, partly charging and partly out of reach. This desk sends the update only to aircraft that are safe to take it, tries it on one of each hardware type first, and puts the old software back if one fails its self-test. The aircraft and releases are invented.

## Try it

The first load can take a minute or two if the app has been idle.

1. Press **Reset sample data**. The fleet table shows why each aircraft is held, for example KT-05 reads **Hold: in flight**.
2. In **Release**, choose **2.5.0** and press **Start canary**. It is refused: **2.5.0 cannot be rolled out. Failed: simulated flight**.
3. Choose **2.4.0**, press **Start canary**, then **Aircraft report back**. KT-04 fails its self-test, the rollout reads **halted**, and KT-01, which had updated, is rolled back.
4. Choose **2.4.1**, press **Start canary**, then **Aircraft report back**. KT-01 and KT-04 read **On 2.4.1**.
5. Press **Send to the rest**, then **Aircraft report back**. Six aircraft are on 2.4.1. Five stay held, each with its reason.

## Why it is built this way

- The server decides who may be updated. Flying, armed, low battery, weak radio link, wrong hardware and silence are checked there, so no screen or script can skip them.
- A release carries its build pipeline results. One failed stage and no aircraft can receive it, however urgent it looks.
- There is one canary per hardware revision, because a fault often shows on only one board.
- Aircraft ask for their update order and report the result. The server never assumes an install worked.

## Technical details

- Java 21, Spring Boot 3, Spring JDBC (`JdbcClient`) with an in-memory H2 database, Bean Validation.
- React 18 and TypeScript, built with Vite and served by the same application.
- REST API. The build pipeline calls `POST /api/releases`. Aircraft call `POST /api/drones/{id}/telemetry`, `GET /api/drones/{id}/update-order` and `POST /api/drones/{id}/update-result`. The screen calls `GET /api/state` and `POST /api/rollouts`.
- One Docker image. `k8s/app.yaml` is a Kubernetes Deployment and Service with health probes.
- Tests run in CI: JUnit for the hold rules, MockMvc tests for the rollout flow and API, Vitest for the screen's status wording.
- Not included: sign-in, aircraft authentication, signed firmware files, a radio protocol, or a database that survives a restart. The sample aircraft are simulated inside the app, and visitors share them.

```sh
docker build -t drone-software-release-desk . && docker run -p 8080:8080 drone-software-release-desk
```
