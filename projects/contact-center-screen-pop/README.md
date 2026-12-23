# contact-center-screen-pop

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://contact-center-screen-pop-demo.tanglement.dev

![eight agent desktops, six of them showing the wrong call](docs/screenshot.png)

When a call rings, the agent's screen should open the caller's account. Contact center platforms resend their messages and deliver them out of order, so a desktop that believes the last message it heard can open the wrong customer. This demo shows that fault across eight agents, fixes it in the database, and shows one index turning a slow supervisor report into a fast one. All agents, callers and calls are invented.

## Try it

1. Read the first screen. It reads **Last message wins** and most desktops are marked red as showing the wrong call. Press a red agent row: **Screen pop** shows the account that agent would see, with a **Wrong screen** warning.
2. Press **Replay shift: ordered by event time**. The same messages now give **0 of 8 desktops show the wrong call**, and the line below counts the resends and late messages ignored.
3. Under **Platform messages**, press a row marked `duplicate` or `late` to read the raw XML or JSON.
4. Press **Run report** and read the database time and the plan below it.
5. Press **Add index**. The same report is many times faster and the plan reads **Index Only Scan**. Press **Drop index** to reset.

## Why it is built this way

- One stored function applies every message, so ordering and duplicate rules hold however many service copies receive messages at once.
- A message only advances a call if its event time is newer, and an ended call stays ended. Arrival time is ignored.
- Each platform has a small adapter into one event shape. Nothing past the adapter knows which platform sent the message.
- The report index holds the queue and start time, plus the two columns the report reads, so the query never touches the table.

## Technical details

- Java 21, Spring Boot 3, JDBC, PostgreSQL 16. The page is plain HTML and JavaScript.
- `POST /api/events/genesys` (JSON) and `POST /api/events/cisco` (XML) take one message each and answer `applied`, `duplicate` or `late`. An unreadable message gets 400.
- PostgreSQL: a PL/pgSQL function with an advisory lock per message id, a trigger that writes each ended call to the history table, a partial index for the open call, and 250,000 history rows generated at start.
- `GET /health`, and `GET /metrics` in Prometheus text format.
- The messages are shaped like Genesys Cloud notifications and Cisco Finesse dialog updates, reduced to the fields used here. The traffic is generated from a fixed seed. Nothing connects to a real platform and no audio is carried.
- One Docker image with its own PostgreSQL, or set `DATABASE_URL` (`postgres://user:password@host:port/db`). Data resets on restart, and visitors share it.
- Tests (`gradle test`, needs PostgreSQL): both adapters, late and duplicate messages, shuffled delivery on four threads, and that the index changes the plan and not the rows.
- Not included: sign-in, live push to the browser, more than one queue of agents.

```sh
docker build -t contact-center-screen-pop . && docker run -p 8080:8080 contact-center-screen-pop
```
