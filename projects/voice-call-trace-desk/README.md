# Why could the caller not hear the agent?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://voice-call-trace-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot 3](https://img.shields.io/badge/Spring_Boot-3-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A caller in a contact center says "I can't hear the agent", and an engineer has to find out why.
This app places test calls inside one program and shows the setup messages and the audio counts.

**Live demo: [voice-call-trace-desk-demo.tanglement.dev](https://voice-call-trace-desk-demo.tanglement.dev)**

All callers and agents are invented. The audio is silence.

![A call with one-way audio: finding, audio numbers and messages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-call-trace-desk/docs/main.webp)

## Try it

The demo is shared by all visitors. A call takes a few seconds.

1. Press **Call with one-way audio**. **Call trace** shows that the agent heard the caller and the caller heard nothing.
2. Under **SIP ladder**, open the **INVITE** line. Its `c=IN IP4` line asks for audio at a private address.
3. Tick **Symmetric RTP fix** and press **Call with one-way audio** again. Audio now arrives both ways.
4. Untick it and press **Call on a bad network**. The caller-to-agent row shows lost packets, jitter and a lower MOS score.
5. Press **12 callers, 3 agents**. In that burst, three billing calls are answered and nine are rejected. Open **The SQL behind this table**.

## What it does

| Part | What it does |
|---|---|
| Buttons | Place single calls or a burst, switch the fix on and clear the calls |
| Calls | Recent calls with skill, agent, state and worst score |
| Queue report | Counts per skill, with the SQL shown |
| Call trace | The finding, setup messages and, for calls with audio, numbers for each direction |

## Why it is built this way

- **Single calls send real packets.** SIP and RTP datagrams cross the loopback network, and the receiver counts loss and jitter. The burst sends no audio.
- **The database picks the agent.** One stored function uses `SKIP LOCKED`, so calls arriving together take different agents.
- **The busy flag sits on the agent row.** The row is checked again when locked. A subquery on the calls table would not be.
- **The finding is rules, not a model.** It reads which direction got audio, then loss and jitter. For a call with audio it names one-way audio, choppy audio from the caller or a healthy call.

![A burst of twelve calls against three agents](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-call-trace-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[Spring REST API]
  A --> C[Caller simulator]
  C -->|SIP and RTP over UDP| S[SIP desk]
  C --> D
  S --> D[(PostgreSQL)]
  D -->|route_call| S
  A --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Java 21, Spring Boot 3 with JDBC |
| Data | PostgreSQL, with a stored function and a trigger |
| Page | One plain HTML page with its own script |
| Tests | JUnit, with call tests on real sockets and a database |

## Run it

Needs Java 21, Gradle and PostgreSQL.

```bash
cd projects/voice-call-trace-desk
export DATABASE_URL=postgres://user:password@localhost:5432/calls
gradle test
gradle bootRun   # http://localhost:8080
```

## Technical details

- **SIP:** INVITE, 100, 180, 200, ACK, BYE, 480 and error replies, with an SDP offer and answer. This is a subset, with no retransmission, registration or authentication.
- **RTP:** a single call has 100 slots of 20 ms each way in G.711, and injected faults withhold some packets. Loss is counted against the simulator's sent total, and jitter follows RFC 3550. MOS is an estimate from a reduced E-model.
- **Private address:** the fault is modelled by not delivering packets sent to it.
- **Data:** old calls are trimmed, and the tests clear the call tables.
- **Not included:** contact center platform connectors, recording, transcoding, TLS or SRTP.
