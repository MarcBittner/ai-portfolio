# Video Request Replay Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://video-request-replay-desk-demo.tanglement.dev)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

For the people who build an agent that turns a request into a video: did it do what was asked, also after a
follow-up message, and is a new version of the agent really better or only luckier on one example?

**Live demo: [video-request-replay-desk-demo.tanglement.dev](https://video-request-replay-desk-demo.tanglement.dev)**

All data is made up. The agent is plain code: no language model is called and no video is rendered.

## Try it

1. Press **Start the guided tour** and follow the six steps, or:
2. Press **Plan the video**, then send **Make it shorter.** The live agent forgets the point you asked for.
3. On **Replay and compare**, set what version B changes and replay 6 to 192 sessions.

## How it decides

- **Code checks what code can.** Length, the points asked for, things ruled out, a voice for the language and the picture shape. Tone, truth and whether people watch are listed as not judged.
- **Pairs, not averages.** Each session runs on both versions. Only sessions whose result changed count, with a two-sided exact sign test.
- **A worse check stops the release**, even when more sessions pass overall.

## Run it

Needs Python 3.11 and Node 22, from this folder.

```bash
cd web && npm ci && npm run build && cd ..
pip install -e '.[dev]'
pytest -q
uvicorn storyreplay.main:app --port 8080
```

## Limits

The request reader is a small set of patterns, the sessions are generated from templates and the speaking rate
is taken as 2.5 words a second. Nothing a visitor types is stored.
