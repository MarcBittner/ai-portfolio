# care-alert-routing-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://care-alert-routing-desk-demo.tanglement.dev

![care team inbox, held messages and hospital event sender](docs/screenshot.png)

When a patient turns up in an emergency room, is admitted or goes home, the people looking after them need to hear about it quickly and only once. This desk reads the hospital's message, works out which patient it is, gives the right care team member a follow-up time, and holds anything it cannot safely route so a person can fix it. All patients, staff and hospitals are invented.

## Try it
The first visit after a quiet spell can take a minute to load.

1. Press **Reset sample data**, then **Emergency discharge**, then **Send message**. A notice says the alert was routed to Sam Ortiz, and the right-hand panel lists each step the message went through.
2. Press **Send message** again. The notice says it was already received, and **Repeats ignored** goes to 1.
3. Press **Unknown facility code**, then **Send message**. It appears under **Held messages**. In **Facility name for LKVW** type a name and press **Register and replay**. The alert reaches Priya Raman.
4. Press **Two patients, one name**, then **Send message**. Under **Which patient is this?** pick **MARIA GARCIA, MRN1007** and press **Confirm patient and route**. She has a behavioural health flag, so the alert goes to Dr. Lena Brooks.
5. In her row of **Care team inbox** press **Acknowledge**, then **Mark contacted**.

## Why it is built this way
- The raw message is stored before anything acts on it, so a held message can be replayed exactly as it arrived after the cause is fixed.
- A repeat is recognised by facility and message number, backed by a unique constraint in the database, because hospital systems often send the same message twice.
- When two roster patients match, the desk does not guess. A wrong match would show one person's hospital visit to another person's care team.
- Routing is a short list of plain rules in one file, and each alert shows the rule that produced it.

## Technical details
- Java 21, Spring Boot 3.3, `JdbcTemplate` with parameterised SQL over an in-memory H2 database in PostgreSQL mode. Schema in `src/main/resources/schema.sql`.
- React 18 and TypeScript, bundled with esbuild into the same jar.
- `POST /api/messages` takes an HL7 v2 ADT message as plain text (MSH, PID and PV1 segments). `GET /api/board` and `GET /api/messages/{id}` read the results.
- JUnit tests cover the parser, the routing rules, repeats, replay after a facility is registered, the patient choice and the alert state order.
- Not included: sign-in, a real message queue, a full HL7 parser, a persistent database. Data resets on restart and everyone visiting shares it. Messages are processed as they are received, one at a time.

```sh
docker build -t care-alert-routing-desk . && docker run -p 8080:8080 care-alert-routing-desk
```
