# voice-call-trace-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://voice-call-trace-desk-demo.tanglement.dev

![a call with one-way audio: the finding, the audio numbers per direction and the SIP messages](docs/screenshot.png)

A caller in a contact center says "I can't hear the agent", and the engineer on duty has to work out why. This desk places real internet phone calls inside one program, sends some to agents over a faulty network, and shows for each call what was said to set it up, how much audio arrived in each direction and the likely cause. All callers and agents are invented.

## Try it

1. Press **Call with one-way audio**. In a few seconds **Call trace** shows the finding: the agent heard the caller, but 0 of 100 audio packets reached the caller.
2. Under **SIP ladder**, open **INVITE**. The line starting `c=IN IP4` asks for audio at `10.20.30.40`, a private address the platform cannot reach.
3. Tick **Symmetric RTP fix** and press **Call with one-way audio** again. Audio now arrives both ways.
4. Untick it and press **Call on a bad network**. Setup succeeds, but the caller-to-agent row shows lost packets, high jitter and a low quality score (MOS).
5. Press **12 callers, 3 agents**. **Calls** shows three billing calls answered and nine rejected, and **Queue report** counts them. Open **The SQL behind this table**.

## Why it is built this way

- Calls are real SIP and RTP datagrams over the loopback network, not rows typed into a table, so the loss and jitter figures are measured by the receiver.
- The database picks the agent, in one stored function using `FOR UPDATE SKIP LOCKED`, so calls arriving together take different agents without waiting on each other.
- The function checks a `busy` flag on the agent row itself. Checking the calls table instead let two calls pick the same agent under PostgreSQL's default isolation; a unique index stays as the backstop.
- The finding is plain rules over the measured numbers, so the same call always gets the same answer.

## Technical details

- Java 21, Spring Boot 3, JDBC, PostgreSQL 16. The page is plain HTML and JavaScript.
- SIP: INVITE, 100, 180, 200, ACK, BYE and 480 over UDP, with SDP offer and answer. This is the subset the demo needs, not a full SIP stack: no retransmission timers, registration or authentication.
- RTP: G.711 packet headers, 20 ms spacing, loss and jitter as in RFC 3550. MOS is an estimate from a reduced ITU-T G.107 E-model. The audio is silence.
- The network faults are injected by the simulated caller. The private address is modelled by dropping packets sent to it.
- One Docker image with its own PostgreSQL, or set `DATABASE_URL` (`postgres://user:password@host:port/db`). Data resets on restart, and visitors share it.
- Tests (`gradle test`, needs PostgreSQL): SIP parsing, loss and jitter, one-way audio and its fix on real sockets, and twenty rounds of simultaneous calls with no agent shared.
- Not included: connectors to commercial contact center platforms, call recording, transcoding, TLS and SRTP.

```sh
docker build -t voice-call-trace-desk . && docker run -p 8080:8080 voice-call-trace-desk
```
