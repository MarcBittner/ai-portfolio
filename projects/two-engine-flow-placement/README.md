# Where should this data flow run, and can it move safely?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://two-engine-flow-placement-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-437291?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Apache Camel 4](https://img.shields.io/badge/Apache_Camel-4-D22128?logo=apache&logoColor=white)](https://camel.apache.org/)

A firm runs an older and a newer platform that pass orders and files to its partners. Someone has to
say which one each flow belongs on, and move it without losing or doubling an order. This app answers
with written rules, runs the same messages through both, and moves the flow while you watch.

**Live demo: [two-engine-flow-placement-demo.tanglement.dev](https://two-engine-flow-placement-demo.tanglement.dev)**

All companies, orders and files are made up. Both engines are small stand-ins written for this demo; no
IBM product (Sterling or webMethods) runs here.

![The first screen: one flow, its facts and where it belongs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-engine-flow-placement/docs/screenshot.png)

## Try it

1. Set **Answer due** to "by the next day". The answer becomes "Leave it where it is" and names rule H. Set it back to "within minutes".
2. Press **Run it on both**. 24 purchase orders go through both engines. 23 match. Order PO-7014 differs in one field: the older engine sends the unit EA (one piece), the newer one CA (a case).
3. Press **Correct it**, then **Move it over**. Three retailers switch one at a time. Order PO-7105 is stopped because its segment count is wrong, and that retailer's later orders wait behind it.
4. Press **Repair and send again**. You see 12 messages taken in, 12 delivered once and 0 doubled, and below, every step of PO-7105.

**Show me (4 steps)** walks the same path. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Answer and rules | Move, leave, or "a person decides" when two rules disagree, with the fact each rule read. Six flows; you can change three facts |
| Run it on both | One day of messages through both engines, compared field by field. Only the older one delivers |
| Move it over | Switches partner by partner, stops a faulty message, repeats one and restarts the router mid-delivery |
| Follow one order | Each step, the engine, where it is now and who acts |
| What moves next | The same rules over all six flows |

## Why it is built this way

- **The two engines share no mapping code.** One runs XML step lists with a waiting folder, the other Apache Camel routes. They share only the envelope reader and a made-up price list.
- **One router delivers.** It writes each message's engine to disk on arrival and takes each Message-ID (the sender's serial number) once. A repeat gets the same answer; other content under that ID is refused.
- **EDI, the standard text format for business documents, is really read.** A wrong segment count gets a rejecting 997 receipt; a repeated control number and a cut-off file each get their own TA1 answer. Codes: ([TA1](https://www.stedi.com/edi/x12/element/I18), [997 set](https://www.stedi.com/edi/x12/element/718), [997 group](https://www.stedi.com/edi/x12/element/716)).
- **A quantity, price or address may never differ unnoticed.** Time stamps may. The old habit of renaming cases to pieces must be kept or corrected before the move.

![A faulty order stopped during the move, with who has to act](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-engine-flow-placement/docs/detail.png)

## Who runs it this way

- [Strangler Fig pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/strangler-fig): a router in front and a move in small steps. The router must not become a single point of failure.
- [RFC 4130, section 5.5](https://www.rfc-editor.org/rfc/rfc4130): a repeated Message-ID should get the earlier reply. Only this rule of AS2 is followed here.
- [Idempotent Receiver](https://www.enterpriseintegrationpatterns.com/patterns/messaging/IdempotentReceiver.html): taking the same message twice safely.
- [B2B integration or managed file transfer](https://www.ibm.com/think/insights/scalability-vs-security-b2bi-or-mft): partner documents on one side, large files on the other. The eight rules are this demo's own.

## Architecture

```mermaid
flowchart LR
  B[Page] --> W[Java HTTP server]
  W --> R[Rules table]
  W --> T[Router: journal, one delivery per ID]
  T --> O[Older engine: XML steps]
  T --> N[Newer engine: Camel routes]
  T --> L[(Journal and delivery files)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Java 21, four Gradle modules |
| Newer engine | Apache Camel 4 |
| Web | The JDK's HTTP server, plain HTML, CSS and JavaScript, Jackson |
| Storage | Append-only files in a temporary folder, no database |
| Tests | JUnit 5 |
| Container | Docker, a trimmed Java runtime on a slim Debian base |

## Run it

Needs JDK 21 and Gradle 8.14.

```bash
cd projects/two-engine-flow-placement
gradle test
gradle :app:run
```

Then open http://localhost:8080. `docker build .` makes the container.

## Technical details

- **Privacy:** no sign-in, no uploads; a random cookie separates visitors, up to 60 at once.
- **Limits:** changing a fact changes the placement, not the sample messages, except the drawing size in a move. On the page the router restarts inside the same process.
- **Data:** invented, built from each message's number.
- **Tests:** each rule, the EDI faults, a process killed between delivery and receipt, 2,000 messages while the switch moves twice, a 200 MB file under a 128 MB heap.
- **Assumptions:** all six flows run on the older platform today; a corrected file comes under a new Message-ID.
- **Left out:** AS2 signing, real SFTP and API endpoints, a flow editor, dashboards, costs, product verdicts.
- **Main choice:** one router in front of both engines. Not taken: each engine remembering its own IDs, which fails when a partner resends after a switch.
- **At ten times the size:** the journal becomes a database with a unique key on the Message-ID, and partner queues become durable.
- **Data location and duties:** server memory and a temporary folder. Real partner addresses and orders would bring duties not assessed here.
