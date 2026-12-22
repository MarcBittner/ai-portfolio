# genetic-test-status-portal

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://genetic-test-status-portal-demo.tanglement.dev

![patient screen asking for a new blood sample](docs/screenshot.png)

Someone waiting on a genetic test wants to know where it is and whether they have to do anything. This portal tells them in one sentence and lets them book the next step: a new blood draw, or a call with a genetic counselor. The care team sees the same order with its lab events, messages and record of who opened it. All people and clinics are invented.

## Try it

1. Press **Reset sample data**. **Maya Okafor** reads "Maya, we need a new blood sample". Pick a time and press **Book blood draw**. The screen confirms the time.
2. Press **Care team view**, then **Send late results for the old tube**. The answer is **Results released: Out of date, ignored**.
3. Press **Send "Sample received"**, then **Send the same event again**. The first is **Applied**, the second **Duplicate, ignored**.
4. Press **Patient view**. Maya now reads "Maya, the lab has your sample", with a window for her results.
5. Press **Priya Natarajan**, pick a time and press **Book counselor call**. The screen confirms the call.

## Why it is built this way

- The patient screen leads with what to do, not with a lab status code. A rejected tube is explained as something that says nothing about their health.
- Every lab event names the tube it is about. Late news about a rejected tube cannot move the order.
- Event ids are primary keys and an order only moves forward, so a system that sends twice does no harm.
- A status change and its patient message are saved in one transaction. The message carries no health detail; it only asks the patient to sign in.

## Technical details

- Java 21, Spring Boot 3, Spring Data JPA with Hibernate, PostgreSQL 16. REST API under `/api`.
- React 18, TypeScript and Sass, built with Vite and served by the same service. Works on a phone.
- The message queue is an outbox table drained by a scheduled job. In production that job would publish to a queue such as AWS SQS or SNS.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` (`postgres://user:password@host:port/db`) when set. Data resets on restart, and visitors share it.
- Tests: JUnit against a real PostgreSQL (repeated and late events, rejected tubes, booking rules, message content, access log) and Vitest for date wording.
- Not included: sign-in and roles (anyone can switch views), a real lab or messaging connection, schema migrations, HIPAA review.

```sh
docker build -t genetic-test-status-portal . && docker run -p 8080:8080 genetic-test-status-portal
```
