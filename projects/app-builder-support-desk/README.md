# app-builder-support-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://app-builder-support-desk-demo.tanglement.dev

![support desk with a data leak ticket open and two failed checks](docs/screenshot.png)

On an AI app builder, people ask for an app in plain words and an agent writes it. When it breaks, they cannot read the code, so a support engineer has to find the fault, fix it, explain it and stop the agent from doing it again. This desk walks one engineer through that for four broken apps. The users, apps and agent transcripts are invented.

## Try it

1. Open the page. Ticket **A client can see everyone's bookings** is selected. Press **Run checks**: two checks fail and the table lists other people's appointments.
2. Press **Use suggested fix**, or edit the query yourself, then press **Run checks** again. All three checks pass and the table shows only Ana's bookings.
3. Under **Answer the user and teach the agent**, press **Send reply and resolve**. The ticket reads **Resolved**, nothing is really sent, and a new rule appears under **Builder agent system prompt**.
4. Open **Task list is blank after a rename** and press **Run checks** to see the real SQL error, `no such column: done`.
5. Press **Reset desk** to start over.

## Why it is built this way

- A ticket resolves only after its checks pass, and the server enforces it. A support reply that says "fixed" should be true.
- SQL fixes run for real against small seeded tables, as two users or on two data sets, so hard-coding the expected answer fails.
- Visitor SQL runs in a separate process with a memory limit and a three second kill, because a runaway query would otherwise freeze the server.
- Each resolved ticket can add one rule to the agent's prompt, named after the ticket, so the prompt grows only from real faults.

## Technical details

- TypeScript throughout. React 18 and Tailwind CSS 4 built with Vite. A small Node 22 HTTP server with no runtime dependencies.
- SQL is SQLite through `node:sqlite`: one in-memory table for each visitor's ticket work, and a throwaway database for each check run.
- The styling ticket is not executed. It reads the source for complete class names, which is how Tailwind decides what to generate.
- Tests (`node --test`) cover every ticket before and after its fix, a hard-coded answer, a refused write, a runaway query, and the resolve rules through the HTTP API.
- Not included: sign-in, a language model (the agent transcripts and suggested replies are written by hand, and new rules do not change any model output), real publishing or email. Work is lost on restart.

```sh
docker build -t app-builder-support-desk . && docker run -p 8080:8080 app-builder-support-desk
```
