# Drone software release desk: update only aircraft that are ready

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drone-software-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-ED8B00)
![Spring Boot 3.3](https://img.shields.io/badge/Spring%20Boot-3.3-6DB33F)
![React](https://img.shields.io/badge/React-61DAFB)
![H2](https://img.shields.io/badge/H2-in%20memory-1F4E8C)

A drone team has new flight software, but part of its fleet is flying, armed, low on battery or
out of reach. This desk sends the update only to aircraft that pass a readiness check, tries it
on a few first, and halts the rollout if one fails its self-test.

**Live demo: [drone-software-release-desk-demo.tanglement.dev](https://drone-software-release-desk-demo.tanglement.dev)**

The aircraft, teams and releases are invented.

![The fleet table with a hold reason beside each aircraft that may not be updated](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drone-software-release-desk/docs/main.webp)

## Try it

The demo is shared, so another visitor may move it while you use it.

1. Press **Reset sample data**. The fleet table gives a reason for each held aircraft. KT-05 reads "Hold: in flight".
2. In **Release**, choose **2.5.0** and press **Start canary**. It is refused because its simulated flight failed.
3. Choose **2.4.0**, press **Start canary**, then **Aircraft report back**. KT-04 fails its self-test, the rollout is halted, and KT-01 is rolled back.
4. Choose **2.4.1**, press **Start canary**, then **Aircraft report back**. KT-01 and KT-04 read "On 2.4.1".
5. Press **Send to the rest**, then **Aircraft report back**. Six aircraft are on 2.4.1. Five stay held, each with its reason.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Release | Picks a release and shows its unit test, simulated flight and bench test results, and the battery it needs |
| Buttons | Start a canary, send to the rest, have the sample aircraft report, or reset the data |
| Fleet | One row per aircraft: name, team, update status, hardware, software, flight state, battery and radio link |
| Release log | The 12 latest events |

## Why it is built this way

- **The server decides who gets an update order.** It checks flight, motors, battery, radio link, hardware and time since last telemetry when it makes the order. The limit: an open order is not withdrawn just because the aircraft then takes off.
- **A failed pipeline stage blocks a rollout.** A release carries three results: unit tests, simulated flight and bench test. If one failed, the start is refused. The server believes what was published, and publishing needs no sign-in.
- **A few aircraft go first.** The canary takes one ready aircraft of each hardware type. A type with none ready gets no canary. Once ready, its aircraft can receive the update at the second step if the release is built for that type.
- **A failed self-test on an open order halts the rollout.** After that, sending to the rest is refused. In this demo a result only changes a record. No software is moved. A report with a note over 200 characters is rejected, failure included.

![A halted rollout, with the rolled back aircraft marked in the table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drone-software-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Build pipeline] -->|publish release| A[Spring REST API]
  D[Aircraft] -->|telemetry, orders, results| A
  B[React screen] --> A
  A --> R[Rollout service and readiness check] --> H[(H2 in memory)]
  S[Sample fleet stand-in] --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21, Spring Boot 3.3, Bean Validation |
| Data | Spring JDBC with H2 in memory |
| Screen | React, TypeScript, built with Vite |
| Tests | JUnit, MockMvc, Vitest |
| Packaging | One Docker image, plus a Kubernetes manifest in `k8s/app.yaml` |

## Run it

Needs Docker. Then open http://localhost:8080.

```bash
cd projects/drone-software-release-desk
docker build -t drone-software-release-desk .
docker run -p 8080:8080 drone-software-release-desk
```

## Technical details

- **Who calls what:** the pipeline posts to `/api/releases`. An aircraft posts to `/api/drones/{id}/telemetry`, reads `/api/drones/{id}/update-order` and posts to `/api/drones/{id}/update-result`. The screen reads `/api/state` and posts to `/api/rollouts`, `/api/rollouts/{id}/advance`, `/api/sample/report` and `/api/sample/reset`.
- **Silence is staged:** each time the state is read, or a rollout is started or sent on, the server marks all aircraft except KT-11 as just heard. So in the untouched sample only KT-11 is silent.
- **Rollout state:** a new rollout is refused while one is marked running, though requests sent at the same instant can get through. A rollout is marked complete only when an update result arrives and no compatible aircraft is left to update. There is no cancel button. To start the sample over, press **Reset sample data**.
- **Privacy and data:** there is no sign-in and no aircraft authentication. Data lives in memory and is lost on restart.
- **Tests:** the hold rules and rollout flow are tested with JUnit and MockMvc, and the status wording with Vitest.
- **Not included:** signed firmware files, a radio protocol, or real aircraft.
