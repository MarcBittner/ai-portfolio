# launch-load-readiness-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://launch-load-readiness-desk-demo.tanglement.dev

![a launch design that passes all three checks](docs/screenshot.png)

A connected product can work well with a few hundred pilot devices and fail when a hundred thousand are sold. An engineering lead has to find that out before the client ships. This desk tests a design against each client program's launch fleet and says whether it is ready, why not, and what to change. The clients, products and readings are invented.

## Try it

The first load can take a minute if the app has been idle.

1. Press **Reset sample data**. All three programs read **Not tested**, and **Connected exercise bike** shows the design that was used in pilot.
2. Press **Run launch-day test**. It reads **Not ready to launch** and all three checks fail: too little capacity, 3 readings counted twice, and 1,498 readings stuck behind unreadable messages.
3. Tick **Skip repeats** and **Park unreadable messages**, then run again. Two checks pass. **Keeps up on launch day** still fails.
4. Set **Kafka partitions** to 24, **Java consumers** to 6 and **Rows per database write** to 500, then run again. It reads **Ready to launch**.
5. Read **Summary for the client**, then pick **Air purifier fleet** and do the same for its launch.

## Why it is built this way

- Delivery is at least once, so every run restarts consumers on purpose. A design that only works when nothing restarts is not ready.
- Repeats are refused by a database key, not by memory in the consumer, which a restart would lose.
- An unreadable message is parked, because one bad firmware build must not stop every other device on its partition.
- The broker sits behind a small interface. The hosted demo is small, so it uses an in-memory log. Setting `KAFKA_BOOTSTRAP` switches to Apache Kafka, and a test runs that adapter against a real broker.
- Capacity is a stated sizing rule, not a benchmark of a small demo server. The screen says so.

## Technical details

- Java 21, Spring Boot 3, Spring JDBC, PostgreSQL, Apache Kafka client.
- React 18 and TypeScript, built with Vite and served by the same application.
- One run sends 3,000 readings from 300 devices, 3 of them unreadable, through the partitioned log into PostgreSQL. Stored, repeated, parked and stuck counts are read back from the database.
- Capacity estimate: each write takes 4 ms plus 0.2 ms per row. It is multiplied by the consumers that have a partition and compared with the launch rate plus 50%.
- REST API: `GET /api/programs`, `POST /api/programs/{id}/runs`, `POST /api/reset`.
- Tests run in CI: JUnit for the three checks, the pipeline against PostgreSQL, the Kafka adapter against an embedded broker, and Vitest for the client summary.
- Not included: sign-in, a schema registry, more than one database, a real load test, or saved history. Results reset on restart, and visitors share them.

```sh
docker build -t launch-load-readiness-desk . && docker run -p 8080:8080 launch-load-readiness-desk
```
