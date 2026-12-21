# Pickup run launchpad

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Turns an existing basketball group chat into a hosted game. Paste an exported chat, and the app finds the players, the standing day and time and the court, shows who actually answers "in", and prefills a game to host. The hosted game gets a public event page with a deep link, a queue of reminders, RSVPs and a recap that names the no-shows. A funnel at the bottom shows how far each new host gets.

## Try it (about 2 minutes)

1. Press **Import crew in one tap** (a sample chat is loaded).
2. Press **Host it and invite the crew**. The name and court come from the chat.
3. Open the public page link, then press **Three crew members RSVP** and **Play the game and write the recap**.
4. Watch the funnel at the bottom move.

## Why it is built this way

Hosting a game is the metric that matters, so the first screen is the shortest path to it: the crew already exists in a chat, so the import fills in everything the host would otherwise type. The reliability column uses only explicit in/out replies; players with no answers show as "no answers yet" rather than a guessed score.

## Technical details

- TypeScript on Node 20, no runtime dependencies; plain HTTP server, in-memory store (resets on restart).
- `src/chat.ts` parses WhatsApp-style exports (line formats, system notices, phone numbers, day/time and court mentions). `src/store.ts` holds games, RSVPs, the funnel, reminders, recap and the public event page (Open Graph tags, deep link `pickuprun://e/<id>`, escaped output).
- Funnel counts distinct users per step: signup, onboarded, import_started, crew_imported, game_drafted, game_hosted, invites_sent, rsvp.
- No LLM is used; the parsing is rule based. Group chats are not stored beyond the derived crew.
- `npm test` compiles and runs `node --test`. `GET /health` returns 200. Container listens on `$PORT`.
