# Feed loss finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://feed-loss-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A field engineer sets up a camera, a tunnel and a satellite link. Ping works, and the video is black.
This app compares a packet capture from each end, finds which packets were lost and why, and names
the setting to change.

**Live demo: [feed-loss-finder-demo.tanglement.dev](https://feed-loss-finder-demo.tanglement.dev)**

The sites and operator reports are invented. The sample captures are real packets from a lab network.

![A black feed: packets over 1,340 bytes never arrive](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/feed-loss-finder/docs/screenshot.png)

## Try it

1. Open **Black picture, ping is fine**. 1,563 of 1,875 packets are lost. The chart shows that packets over 1,340 bytes never arrive.
2. Press **Test the usual fixes**. Lower bitrate, resends and parity do not help. Smaller packets fit. Press **Write the change sheet** for the commands, the proof and the way back.
3. Press **Load the captures after the change**. The size fault is gone, and the next one shows: the feed needs 1,475 kbit/s, the link carries 998.
4. Press **Load the captures after the change** again. All 350 frames are shown.
5. Open **Picture freezes on the satellite link**, press **Test the usual fixes** and set **Longest delay the operator accepts** to 1000. The advice moves from resends to parity, because resends need 2.4 seconds.

## What it does

| Part | What it does |
|---|---|
| Finding | The cause, the change, and what to leave alone |
| What each usual fix would do on this link | Sends the captured feed again, with each change, over a model of the measured link |
| Try your own settings | The same test with your bitrate, packet size and protection |
| Change sheet | Commands, proof, way back, and a sentence for the operator |
| How the cause was found | Five checks with counts, two charts, the lost packets and a Wireshark filter |
| Your own captures | Reads your two pcap or pcapng files in the browser |

## Why it is built this way

- **Packets are paired by content, not by address or clock.** RTP and SRT packets are paired by their own numbers, MPEG-TS by a hash. So address translation and wrong clocks do not matter: the lab's second clock is 2.4 seconds off. The limit: a media server that rewrites the stream breaks the pairing.
- **The verdicts are checked against the link's own drop log.** The lab link wrote down what it dropped and why. In the tests the app names the same cause for more than 99.7% of the packets in each of six recordings. The limit: this is one lab, not a field trial.
- **A full link is recognised by replaying its buffer.** The app looks for the rate and buffer that explain the drops. It found 998 kbit/s and 40 kB. The lab was set to 1,000 and 40. The limit: if the link was full from start to end, its buffer cannot be read, and the app says so.
- **The advice was followed in the lab.** Rounds two and three were recorded with the values from the change sheet before them. The predicted load was within 5%. The limit: a prediction knows only what the capture shows, so after the first fix the slow link still came as news.

![The fixes compared on the full link](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/feed-loss-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[lab/record.py: namespaces, ffmpeg, tcpdump] --> S[Sample captures]
  O[Your two captures] --> P[pcap.ts: read packets]
  S --> P
  P --> M[match.ts: pair both ends]
  M --> D[diagnose.ts: one cause per lost packet]
  D --> R[replay.ts: test the fixes]
  R --> A[advice.ts and sheet.ts: change sheet]
  F[FastAPI] -. serves page and samples .-> B[Browser runs all of this]
```

## Stack

| Layer | Choice |
|---|---|
| Analysis and page | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn, static files only |
| Lab | Python, Linux network namespaces, nftables, tcpdump, ffmpeg |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/feed-loss-finder
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest -q
python -m uvicorn lossfinder.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** your captures stay in the browser tab. The server accepts no files. A reload forgets them.
- **Reads:** pcap and pcapng, IPv4 and IPv6, VLAN tags and IP fragments, up to 100 MB a file. RTP with H.264 or H.265, SRT, and MPEG-TS over UDP. Not TCP, and nothing inside an encrypted tunnel.
- **Frames shown** is a strict count: after damage, nothing counts until the next whole key frame. MPEG-TS and SRT need captures without a snap length for this.
- **Samples:** 14 seconds each. `lab/samples.sh` records them again, with root and Python 3.12. The satellite is a delay, a loss rate and an outage, not a radio.
- **Model limits:** resends are assumed to be asked for after one round trip. Real SRT may resend less, so its load is an upper limit.
- **Round trip:** RTP and MPEG-TS captures do not show it. For your own files, type in your ping time.
- **Not included:** live capture, device control, saved work.
