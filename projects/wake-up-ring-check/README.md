# Wake-up Ring Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wake-up-ring-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-437291?logo=openjdk&logoColor=white)
![Spring Boot 3.5](https://img.shields.io/badge/Spring_Boot-3.5-6DB33F?logo=springboot&logoColor=white)
![Hibernate](https://img.shields.io/badge/Hibernate-59666C?logo=hibernate&logoColor=white)
![MariaDB](https://img.shields.io/badge/MariaDB-003545?logo=mariadb&logoColor=white)

A bedside alarm that rings an hour late spoils a customer's morning, and support hears of it only afterwards.
This app works out the evening before which devices will ring wrong, says why, repairs them over the air, and uses the
customer's phone when the device cannot be repaired in time.

**Live demo: [wake-up-ring-check-demo.tanglement.dev](https://wake-up-ring-check-demo.tanglement.dev)**

All devices, places and customers are invented.

![Asked and real ring times for the night the clocks change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wake-up-ring-check/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. 10 of 19 wake-ups will go wrong, and 7 of those devices are in sync with the cloud. **New York** is open: it will ring at 07:30 instead of 06:30.
2. Read **Repairs tried on a copy of this device**, then press **Send exact ring times**. The row turns to *On time* once the device reports back.
3. Open **Toronto** and press the same button. The device confirms the new version but did not store it, so the row stays red. Press **Use the customer's phone**. **Halifax** runs the same firmware and is offered the phone at once.
4. Open **Denver**, which is offline. Press **Use the customer's phone**, then **Plug in device**. It fetches the new alarm time, and **What happened** shows the phone alert being called off.
5. Set **Night** to *Thu 11 March, an ordinary night*. Phoenix is right here. Then choose *Tue 16 March, exact ring times run out*: New York is wrong again, and **Send it as a new version** now gives it the right offset.

## What it does

| Part | What it does |
|---|---|
| Night | Each wake-up on a time line: when the customer asked, when the device will really ring |
| Device panel | The reason, what was sent against what the device holds, and each repair with its predicted result |
| Repair all | Carries out the planned repair for each device that has one |
| Cause a fault in the bedroom | **Unplug device** cuts the broker connection, **Lose next message** drops a message |
| Customer's phone app | Change a time, the days or a skipped date |
| Check a device of your own | Paste a shadow document and get the same judgement. Nothing is stored |

## Why it is built this way

- **It judges the ring, not the version number.** The app computes the ring time from what the device holds: alarms, clock rule, clock error. It is only as right as the device's own report.
- **A repair is tried before it is sent.** The planner applies each document to a copy of the device, smallest repair first, and picks the first one that puts the coming morning right, and only that one.
- **A confirmation is not trusted.** The report is compared with the content that was sent. When a firmware confirms exact ring times and drops them, other devices on that firmware are offered the phone instead. The first such device has to fail before this is known.
- **A message is sent only after its row is saved.** An unanswered document is sent again, three attempts in total. After the third attempt the phone is offered.
- **Old news does not win.** Connections are numbered, so a late "connection lost" does not mark a returned device offline. A change made on an outdated screen is refused.

![A device that confirmed a repair without storing it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wake-up-ring-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|REST| A[Spring Boot]
  A --> P[Judge and planner, plain Java]
  A -->|Hibernate| D[(MariaDB)]
  A <-->|shadow topics| M[Mosquitto broker]
  M <-->|one connection each| V[Virtual devices]
```

## Stack

| Layer | Choice |
|---|---|
| API | Java 21, Spring Boot 3.5, Hibernate through Spring Data JPA |
| Data | MariaDB |
| Devices | MQTT through Eclipse Paho and Mosquitto |
| Page | TypeScript, React 18, Vite |
| Tests | Groovy with Spock, and Vitest |

## Run it

Needs Docker.

```bash
docker build -t wake-up-ring-check .
docker run --rm -p 8080:8080 wake-up-ring-check
```

Then open `http://localhost:8080`.

## Technical details

- **Privacy:** no sign-in. Visitors share the sample data. A pasted document is not kept. A phone alert is a database row, no real phone is reached.
- **Virtual devices:** 20 devices, code in the same process, each with its own broker connection and last will. Topics and documents follow the shape of the AWS IoT device shadow. AWS is not called.
- **Clock rules:** firmware 4 holds a POSIX TZ string, older firmware a fixed offset. `/health` shows the version of the server's time zone data.
- **Limits:** the check is started by a person, for 20:00 Pacific time and the 14 hours after it. Exact ring times cover 72 hours. A device that reports content it does not use is not caught. A pasted document may have 60,000 characters.
- **Data:** a container restart brings back the sample data. `MARIADB_URL` and `MQTT_URL` point the app at your own servers.
- **Tests:** ring times worked out by hand for both clock changes, the repair choices, and the whole path against a real MariaDB and Mosquitto.
- **Not included:** customer accounts, device certificates and a rollout to millions of devices.
