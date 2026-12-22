# ticket-vs-problem-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ticket-vs-problem-demo.tanglement.dev

![discovery desk screen](docs/screenshot.png)

A parts distributor asks for an AI chatbot to stop "where is my order?" calls. The people who do the work describe a bigger problem. This demo puts the two side by side, shows where AI helps and where a plain screen is better, writes the one-page case for an executive, and tests a prototype before calling it ready. The company, people and numbers are all invented.

## Try it
1. Read the top of the page: the chatbot ticket, and the share of lost time that status calls really are.
2. In the table, change **“Where is my order?” calls times a week** from 60 to 400. The recommendation under **2. Options** moves to the text message. Change it back to 60.
3. Under **Add a line from your own interview**, type `We shipped a filter that does not fit that model year and it came back` and press **Sort this note**. It is filed under wrong part returns, and the screen says whether a model or keyword rules sorted it. A model can take about ten seconds.
4. In section 4, press **Start test session**, then **Check stock**, then **2 ship today, 4 arrive Thursday**. Your time and answer are recorded in a table.
5. Press **Load 4 earlier sessions**. With your correct answer the line reads *Ready to ship*. A wrong answer holds the release and says why.

## Why it is built this way
- Counts come from people and arithmetic is done by code, so anyone in the room can challenge a number and see what changes.
- A language model only files free-text notes. It must quote words that are really in the note; if it does not, or it is down, keyword rules take over and the screen says so.
- Three of the six options use no AI, because the answer is a lookup or a sum and a model could only get it wrong.
- The bar for shipping is set before testing, so a prototype cannot pass just because people liked it.

## Technical details
- TypeScript throughout: React 18 built with Vite, and a small Node 22 HTTP server with no web framework.
- The discovery arithmetic and release gate are one module that the page imports directly. The server does two things: serve the page and `POST /api/sort`.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint; without it keyword rules are used. Model calls are capped per minute.
- Tests (Vitest) cover the ranking, recommendation, memo, release gate, the checks on model replies and the API.
- Not included: sign-in or saved data (reloading starts over), a prototype for the other five options, and real interviews.

```sh
docker build -t ticket-vs-problem-desk . && docker run -p 8080:8080 ticket-vs-problem-desk
```
