# Dropped call proof desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dropped-call-proof-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A call drops, and the carrier, the company's own phone equipment and Amazon Connect each tell a different story.
This desk reads the recorded network packets from both sides of the firewall, says who dropped the call, and
shows the packets that prove it. Then it tries the repair on the same calls before anyone touches the real system.

**Live demo: [dropped-call-proof-desk-demo.tanglement.dev](https://dropped-call-proof-desk-demo.tanglement.dev)**

All calls, offices and phone numbers are invented. A small simulator writes the sample captures.

![A call that died after 15 minutes, its owner and the proof](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dropped-call-proof-desk/docs/screenshot.png)

## Try it

1. Open **Long calls die after 15 minutes**. The verdict reads "Our firewall, Proven". In the message list, 7 re-INVITEs stop at the firewall.
2. Clear the box **Capture outside the firewall**. The verdict drops to "Likely, not proven" and names the file that would settle it. Tick the box again.
3. Press **Put this repair in the form**, then **Replay all six calls**. The ticket is fixed, and the change is ready for change control.
4. Set **UDP flood limit for one source** to 5000 and replay. **Voice breaks up around 11 o'clock** is fixed, yet the desk says "Do not make this change yet": at 220 calls the limit would drop 55% of the audio.
5. Open **Line went dead in the middle of a sentence**, then **Ticket to the carrier**. You get a text with the Call-ID, the times and the cause code.

## Screens

| Screen | What it does |
|---|---|
| Six tickets | Verdict, proof and messages for each call, and a form that replays the calls with changed settings |
| Your own capture | Reads your `.pcap` or `.pcapng` files, a firewall log, and Amazon Connect contact records and flow logs |

## Why it is built this way

- **The rules see the files and not the simulator.** `diagnose.py` gets captures and logs as bytes and text, for samples and uploads alike. Limit: the same project wrote both, so real captures will hold cases that the rules do not know.
- **A missing proof file leaves the owner open or "likely".** A capture filtered to SIP is not taken as silence. One test takes evidence away in 144 combinations, and no verdict names a wrong owner. Limit: this was tried on the six sample calls.
- **Two clocks become one time line.** The quickest packet in each direction gives the clock difference, as in NTP. Limit: log and record clocks are not measured, so a match may be 10 seconds off.
- **A repair must also hold at peak.** The review works out ports and packets for the busiest hour, and who can reach the SIP port. Limit: it counts 4 ports and 50 packets a second for a call, which fits G.711 with 20 ms packets.

![The repair tried on six calls, with the limits at peak](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dropped-call-proof-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> S[simulate.py: carrier, firewall, SBC, contact flow]
  S -->|captures and logs| D[diagnose.py: who dropped it]
  B -->|own files| A --> D
  D --> R[desk.py: compare today with the change]
  R --> P[papers.py: ticket, note, change request]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| Service | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Packet reading | Own reader for pcap, pcapng, SIP and RTP headers, in Python |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/dropped-call-proof-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
cd web
npm ci
npm test
npm run build
cd ..
uvicorn callproof.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** uploaded files are read in memory for one request and are not stored. Tickets show four digits of a phone number.
- **Real calls:** numbers and recordings can be health data under HIPAA. Run your own copy for those, not the public demo.
- **Limits:** SIP over UDP on IPv4, 8 MB a capture, 200,000 packets. Encrypted SIP and SIP over TCP are not read. Audio on the trunk to Amazon Connect is not in the sample captures.
- **Faults it knows:** lost ACK, refused or missing call refresh, silent audio, lost audio, a cut with a cause code, a contact flow that hangs up, a refused call.
- **Tests:** captures typed out by hand with known answers, damaged files, and each repair against its own ticket.
- **Assumption:** the sample company forwards calls from its SBC to an Amazon Connect number over a second trunk. Numbers claimed in Amazon Connect itself leave no packets to capture on your side, so there only the contact record and the flow log remain.
- **Main choice:** the service keeps no state, so visitors do not disturb each other and a restart loses nothing. A shared case list was left out for that reason.
- **Left out:** live capture, audio playback, sign-in, and sending tickets to Zendesk or the carrier.
- **At ten times the size:** read captures in a worker queue and keep the results, since two uploads are read at a time.
