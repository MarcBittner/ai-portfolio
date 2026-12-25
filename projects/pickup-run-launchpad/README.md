# Pickup run launchpad: turn a group chat into a hosted game

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pickup-run-launchpad.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A basketball group chat already knows who plays, when and where, but someone still has to
type it all in to set up a game. Paste an exported chat and this app fills in the game,
makes a public page for it and writes a recap.

**Live demo: [pickup-run-launchpad.demo.tanglement.ai](https://pickup-run-launchpad.demo.tanglement.ai)**

The sample chat and its players are invented.

![Players found in a chat, with their in and out replies](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pickup-run-launchpad/docs/main.webp)

## Try it

1. A sample chat is loaded. Press **Import crew in one tap**. It finds six players, Saturday 9am and a park.
2. Press **Host it and invite the crew**. A public page link and a list of notifications appear.
3. Press **Three crew members RSVP**.
4. Press **Play the game and write the recap**. The recap names one no-show.
5. Watch the **Activation funnel** at the bottom.

## What it does

- **Import the group chat:** reads players, a day and hour from the first mention in each message, and the court.
- **Host the game:** run name and court, filled in from the chat.
- **Event page, reminders and recap:** a public page with RSVP buttons and an app link.
- **Activation funnel:** how many hosts reached each step, across everyone using the demo.

## Why it is built this way

- **The import comes first.** The chat already holds the crew, so the host starts from a paste and can change the name and court.
- **Reliability comes from reply words.** It is the share of in replies among in and out replies. The match is by words, so it misreads ordinary sentences: "see you in June" counts as yes.
- **The table does not score silence.** A player with no replies shows "no answers yet" instead of a percentage.
- **The funnel counts hosts, not clicks.** Each step counts distinct host ids, and an "in" reply is credited to the host of the game. A page reload makes a new id.
- **Reminders are written, not sent.** The app lists the text and timing of each notification and has no sender.

![A recap with a no-show and the funnel](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pickup-run-launchpad/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> S[node:http server]
  S --> C[Chat parser]
  S --> M[(Games and events in memory)]
  M --> E[Public event page]
```

## Stack

| Layer | Choice |
|---|---|
| Web | Plain HTML and JavaScript, server rendered event page |
| Server | TypeScript on Node, `node:http`, no runtime package |
| Data | In memory |
| Tests | The Node test runner |

## Run it

Needs Node 20. Newer versions fail the `npm test` script as written.

```bash
npm ci
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Chat format:** lines with a date, a time, a name and a message, as in a WhatsApp export. The parser guesses at system notices from words such as "left" or "joined", so it can drop a real message or add a player from a notice. No model is used.
- **Event page:** carries Open Graph tags and a `pickuprun://` app link. Names and titles are escaped.
- **Privacy:** there is no sign-in. The server keeps the parsed crew, including phone numbers found in messages. Anyone with a game address can read its page and crew names. Do not paste a real chat.
- **Data:** resets when the server restarts.
- **Tests** cover the parser, hosting, the funnel, the recap, reminders and escaping.
- **Not included:** an app, real notifications and a database.
