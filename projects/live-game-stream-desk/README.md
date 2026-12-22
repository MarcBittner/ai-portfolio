# live-game-stream-desk

![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg?branch=main)

**Live:** https://live-game-stream-desk-demo.tanglement.dev

![a live youth soccer stream with a score overlay, the filming phone's network controls and the upload history](docs/screenshot.png)

A parent films a youth soccer game on a phone and the family watches live from somewhere else. Phone signal at a field is often poor. This demo shows what viewers get when it drops, what to tell them, and how a goal becomes a short clip. The match, teams and network conditions are invented.

## Try it

1. Wait for **Families can see the game**. The video is live, with the score in the top left corner.
2. Press **Goal: Hawks**. The score changes when the video reaches that moment. Under **Highlight clips**, press **Play clip** when it appears.
3. Press **Weak signal**, then wait 15 seconds. The blocks under **Last minute of uploads** turn orange as the phone sends a smaller picture, and **Tell the family** explains it.
4. Press **No signal**, wait 15 seconds, then press **Good signal**. Missed seconds show in red and in **Game lost to viewers**.
5. Press **Compare sender designs** to replay one rough 90 seconds with and without adaptive quality.

## Why it is built this way

- The phone lowers quality before it falls behind, and gives up on a two second block after 12 seconds. A live viewer is better served by a soft picture now than a sharp one a minute late.
- The score follows the programme time written into the stream, not the clock. A goal tapped on the phone does not appear before the viewer sees it.
- A clip is joined from the stream's own blocks without re-encoding, so it is cheap on a small server. All its blocks come from one quality level so they join cleanly.
- The sender design is compared by replaying the same network through both, so the choice rests on seconds lost rather than opinion.

## Technical details

- Go server: live and replay HLS playlists (sliding window, discontinuities, programme date-time), clip cutting with FFmpeg, game state in memory.
- FFmpeg draws the match and packages it as H.264 and AAC in two second MPEG-TS blocks at 720p, 480p and 240p, when the image is built.
- React and TypeScript front end. `web/src/sdk/gameStream.ts` is the player function other screens would call, built on hls.js with native HLS as the fallback.
- The phone and its network are a deterministic model (`internal/stream/sim.go`): the server publishes each block when the modelled upload would have finished.
- Tests: Go tests for the upload model, playlists, clip selection and API, and a Vitest test for score timing, all run in CI.
- Not included: a real camera or RTMP or SRT ingest, transcoding during the game, sound from a real match, a CDN, DRM, sign-in, or native mobile apps. Games reset on restart.

```sh
docker build -t live-game-stream-desk . && docker run -p 127.0.0.1:8080:8080 live-game-stream-desk
```
