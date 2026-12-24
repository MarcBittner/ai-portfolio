# Wake Alarm Drift Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wake-alarm-drift-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-437291)
![Spring Boot 3.5](https://img.shields.io/badge/Spring_Boot-3.5-6DB33F?logo=springboot&logoColor=white)
![Hibernate](https://img.shields.io/badge/Hibernate-59666C?logo=hibernate&logoColor=white)
![H2](https://img.shields.io/badge/H2-in--memory-1021FF)
![MQTT](https://img.shields.io/badge/MQTT-660066?logo=mqtt&logoColor=white)

A bedside device rings from its own memory, so an alarm changed on the phone only counts once the
device has it. This desk finds the alarms that will ring at the wrong time tonight, says why, and
repairs them before anybody oversleeps.

**Live demo: [wake-alarm-drift-desk-demo.tanglement.dev](https://wake-alarm-drift-desk-demo.tanglement.dev)**

All devices and alarms are invented.

![The evening before the clock change, with eight alarms that will go wrong](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wake-alarm-drift-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. It is Saturday evening, the clocks change at 02:00, and 8 of 24 alarms will go wrong.
2. Open **BD-2093**, set **Network fault** to *Deliver an old message late* and press **Repair this device**. The repair is confirmed, the old message undoes it, and the desk notices and sends again.
3. Open **BD-3120**, which is offline, and press **Warn the customer**. Then press **Bring back online**: somebody had used its buttons meanwhile. **Use the safe merge** keeps 06:00, the time that rings first.
4. Press **Repair all 8**. One device needs a decision: open **BD-3188** and press **Use the safe merge**.
5. Press **Run the night**. Each device runs its own alarm loop, and 21 of 21 alarms ring on time.

## What it does

| Part | What it does |
|---|---|
| Wrong in the next 24 hours | Each device with what it will do, why, and how long is left, soonest first |
| Device panel | Saved alarm beside held alarm, the repair with its effect, and every message in order |
| Connection | Takes a device offline, loses its messages or answers, or delivers an old message late |
| Run the night | Moves the clock to noon and compares saved, predicted and real ring times |
| Check your own device state | Judges a pasted state document, or a list of them, by the same rules |

## Why it is built this way

- **Only the device's own report counts as delivered.** The broker's receipt proves nothing about the bedside. A repair closes when the device reports the saved revision, the same content, and a next ring at the right moment. No answer means another try, four at most, then a warning to the customer.
- **A fixed offset is chosen for the ring, not for now.** Older firmware holds one UTC offset. The desk sends the one that is right when the alarm is due, and says what that does to the clock face. In autumn, sending too soon would cause an extra ring, so the plan says how long to wait.
- **A retry never carries an old alarm.** The outbox stores that a device needs an update, not the message. Every try reads the newest revision.
- **Contradictions lean towards ringing.** If phone and device were both changed, fields changed on one side are taken over. For two times the sooner ring wins. An alarm switched off on one side and moved on the other stays on. A person confirms.
- **The prediction is tested against something else.** The simulated firmware ticks through every minute and shares no calculation with the predictor. The tests compare both on 1,500 random alarms, most of them around clock changes.

![Phone and device disagree, with the safe merge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wake-alarm-drift-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[Spring REST API]
  A --> D[Desk: verdict, plan, merge]
  D --> H[(H2 through Hibernate)]
  O[Outbox with retries] --> H
  O -->|desired| M{{MQTT broker}}
  M -->|desired| R[Simulated devices]
  R -->|reported, presence| M
  M -->|reported, presence| D
```

## Stack

| Layer | Choice |
|---|---|
| API | Java 21, Spring Boot 3.5 |
| Data | Hibernate through Spring Data JPA, H2 in memory |
| Messages | MQTT with QoS 1: Moquette broker, Eclipse Paho clients |
| Screen | HTML, CSS and JavaScript without a build step |
| Tests | Groovy with Spock |

## Run it

Needs Docker, or Java 21 and Gradle 8 for the tests.

```bash
docker build -t wake-alarm-drift-desk .
docker run --rm -m 256m -p 8080:8080 wake-alarm-drift-desk
# open http://localhost:8080

gradle test
```

## Technical details

- **Shared demo:** visitors work on the same devices. An edit based on an old revision is refused with a reason, and each change locks its device row. A restart brings the sample evening back.
- **Privacy:** no sign-in. Pasted state documents are judged and forgotten.
- **Tests:** clock changes, merges and plans were worked out by hand first. The rest drive the whole app over HTTP and MQTT: lost answers, late messages, silent devices, two editors at once.
- **What it cannot know:** a change made on an offline device. If you run the night with BD-3120 still offline, its prediction is wrong, and the result says so.
- **Limits:** one wake alarm per device. For fixed-offset firmware a repair may hold for one ring only, and the panel says when to send again. The phone warning is recorded, not sent. H2 runs in MySQL mode, but the app was not tested on MySQL.
- **Not included:** device registration, broker sign-in and TLS, and more than one server process.
