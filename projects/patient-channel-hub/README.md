# One patient timeline from two health system feeds

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patient-channel-hub-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-007396?logo=openjdk&logoColor=white)
![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F?logo=springboot&logoColor=white)

A patient's records often sit in separate health systems. This app shows feeds
from two of them as one timeline.
A visit the patient confirms is sent back to the health system, which the demo simulates.

**Live demo: [patient-channel-hub-demo.tanglement.dev](https://patient-channel-hub-demo.tanglement.dev)**

All people and data are invented.

![The page with both feeds delivered and one patient timeline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-channel-hub/docs/main.webp)

## Try it

Visitors share the data, so press **Reset demo** first.

1. Press **Deliver Lakeside feed**. The table shows 4 added and 1 stale (an old version of a visit that arrived late). Press it again: it shows 4 duplicate and 1 stale, and the timeline does not change.
2. Press **Deliver Hillcrest feed**. Two records are added and two are held, because their patient IDs are not linked to anyone.
3. Under "Records held until identity is checked", press **Link to Dana** on the `HC-5550` row: refused, the birth date differs. Press **Link to Dana** on the `HC-9921` row. The chest X-ray report joins the timeline.
4. Press **Take Hillcrest EMR offline**, then **Confirm visit** on the mammogram. The write-back shows "retrying". Press **Bring Hillcrest EMR back**: it shows "delivered", and the column "Times the EMR received it" shows 1.
5. Press **Read another patient's timeline**, then **Lakeside writes to Hillcrest's feed**. Both get HTTP 403 and appear in the audit table.

## What it does

| Part | What it does |
|---|---|
| Health system feeds | Sends a sample bundle of records for Lakeside or Hillcrest and lists what happened to the records, Patient entries left out |
| Timeline | One patient's visits, results, bills and messages |
| Records held | Unlinked patient IDs, with number waiting |
| Write-back to the EMR | Each confirmation with its state, attempts and times received |
| Access control and audit | Two calls that get refused, and the latest 8 audit entries |

## Why it is built this way

- **A resent record does not show twice.** A record is filed by source, type and ID. For ordinary whole-number versions, the same one again is a duplicate and a lower one is stale. The limit: a changed record that keeps its version number is ignored, and record and patient IDs are cut to 160 characters.
- **A record under an unlinked patient ID stays off the timeline.** Linking it needs a matching birth date. The limit: names are not compared, IDs already linked are trusted without a check, and only references starting `Patient/` are read, subject first.
- **A confirmation waits out an EMR outage.** It is queued once per visit and retried with growing gaps. The limit: the queue lives in memory, so a restart or **Reset demo** loses it, and a later change to the visit sends nothing new.
- **Calls under `/api` check the caller's token.** A signed token carries a 10 minute expiry, scopes and, where needed, one patient or source system. The limit: the demo hands tokens to whoever asks, and its `/demo` calls need none.

![A refused link, a linked record and a delivered write-back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-channel-hub/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|token request| T[Demo token endpoint]
  B -->|API calls with bearer token| S[Spring Security checks]
  B -->|demo calls, no token| H
  S --> A[REST API]
  A --> H[Hub rules and in-memory state]
  H --> E[Simulated EMR]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Java 21 |
| Server | Spring Boot 3.3 with the Spring Security OAuth2 resource server |
| Tokens | JSON Web Tokens signed with an RSA key |
| Front end | JavaScript, HTML and CSS, no framework |
| Data | In memory, no database |
| Tests and build | JUnit, Spring MockMvc, Gradle, Docker |

## Run it

Needs JDK 21 and Gradle, no wrapper.

```bash
cd projects/patient-channel-hub
gradle test bootJar
java -jar build/libs/app.jar   # then open http://localhost:8080
```

## Technical details

- **Privacy:** there is no user login, and whoever can reach the app can get the demo tokens and change the data. Do not put real patient data in it.
- **Token checks:** signature, issuer, audience and expiry. A patient token reads and confirms for its own patient. A feed token writes its own source's feed.
- **Audit:** it records completed feed deliveries, confirmations, links and birth date refusals. It skips allowed reads, failed deliveries, resets and bad tokens. It keeps up to 100 entries, until a reset.
- **Linking:** the birth date comes from the Patient resource stored for that source. A caller with the link scope can move a linked ID to another person if that birth date matches them.
- **Limits:** a bundle holds at most 50 entries. The store holds at most 300 clinical records; past that, new ones are rejected until a reset. Once 300 Patient resources are stored, later ones, updates included, are not kept.
- **Data:** two sample FHIR R4 shaped bundles and two preset people. Tests cover redelivery, held records, an outage and token scopes. The `/api` calls are in `src/main/resources/static/openapi.yaml`.
- **Not included:** full FHIR validation, a real identity provider or EMR connection, or a way to unlink a record.
