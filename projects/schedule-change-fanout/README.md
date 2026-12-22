# schedule-change-fanout

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://schedule-change-fanout-demo.tanglement.dev

![push notification in the dead-letter queue while email and text were sent](docs/screenshot.png)

A coach moves or cancels a youth sports game shortly before kickoff. Both teams need to hear about it once, the shared calendar has to be right, and a broken push notification service must not hold up email or text messages. This demo is the back end for that. All teams and people are invented.

## Try it

1. In the kickoff time list (the third one) choose **Sat 13:00**, press **Move game**, then **Run workers**. Five services handle the one change and 30 messages go to the two teams.
2. Press **Take push provider down**, **Cancel game**, then **Run workers** four times. Email and text messages go out on the first press. Push retries and then shows **dead** after four attempts.
3. Press **Restore push provider**, **Replay dead letters**, then **Run workers**. The missing push messages are sent.
4. Press **Deliver every event again**, then **Run workers**. The message count does not change and **duplicates blocked** rises.
5. Press **Rain out every field**, then **Run workers**. All remaining games are cancelled in one transaction and everyone is told.

## Why it is built this way

- The schedule row, the event and the outbox row are saved in one transaction, so a change cannot be saved without its notice.
- Each service has its own delivery row, so one can fail and retry without stopping the others.
- A unique key on event and person makes a repeated delivery harmless.
- Each game carries a version. A late retry of an older change is dropped instead of telling families the wrong time.

## Technical details

- TypeScript on Node.js 22, run directly with no build step and no runtime dependencies. SQL through `node:sqlite`.
- `src/schema.sql` holds the tables and keys, `src/desk.ts` the outbox, the five services, retries and dead letters, and `src/server.ts` the HTTP API.
- Each visitor gets a separate in-memory database.
- Tests cover the outbox, repeat delivery, a dead provider and replay, overtaken changes, field conflicts, rejected input, session separation and a full rainout.
- Not included: real message providers, a real queue between separately deployed services, and sign-in. The retry clock jumps forward instead of waiting.

```sh
docker build -t schedule-change-fanout . && docker run -p 8080:8080 schedule-change-fanout
```
