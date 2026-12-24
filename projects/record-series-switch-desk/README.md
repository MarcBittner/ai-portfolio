# Record Series Switch Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://record-series-switch-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-437291)
![Spring Boot 3.5](https://img.shields.io/badge/Spring_Boot-3.5-6DB33F?logo=springboot&logoColor=white)
![Angular](https://img.shields.io/badge/front_end-Angular-DD0031?logo=angular&logoColor=white)
![H2](https://img.shields.io/badge/database-H2-1021FF)

An archive replaces a records system that people still use. The record counts match, yet a closed record may now be public, a file changed, or an edit lost. This app says whether a record series may move today, moves it while staff keep editing, and can take it back.

**Live demo: [record-series-switch-desk-demo.tanglement.dev](https://record-series-switch-desk-demo.tanglement.dev)**

All records are invented.

![The desk refuses a series because 12 closed records would open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/record-series-switch-desk/docs/screenshot.png)

## Try it

1. Read the answer for **Harbor pilot and vessel casualty files**: *No. 12 closed records would open to the public.* All 240 records were copied, but 65 differ. Press **Use every rule that breaks nothing**. Four rules change and two damaged files are left.
2. Press **Load spare copy** for `HP-000144`. It is refused: the spare is damaged too. Press **Move with damage**, then **Load spare copy** for `HP-000087`. The answer turns to *Yes*.
3. As staff, press **Look up** for `HP-000010`, set **Access** to *S: Staff only* and press **Save edit in the old system**. No loading rule knows code S. Press **Switch to the new system**: the check inside the switch finds the record and nothing moves.
4. Press **Use this rule** next to *Load code S (Staff only) as closed*, then **Switch to the new system** again. The new system now answers.
5. Change the **Title** to `Letter from Dvořák`, press **Save edit in the new system**, then **Go back to the old system**. It is refused: the old system has no ř. Save `Letter from Dvorak` and go back. The edit is still there.

## What it does

| Part | What it does |
|---|---|
| Series | One with wrong rules, one ready to move, one whose copy stopped after 40 of 60 records |
| What is in the way | Differences by cause, worst harm first, with rule changes and their measured effect |
| Staff keep working | Shows a record in both systems and sends an edit to the one that answers |
| Loading rules | Character set, two-digit years, file transfer and access codes. **Break it** stops the next copy halfway |
| What happened | The log, and **Download sign-off report** |
| Compare your own exports | The same comparison for two CSV exports you paste or open |

## Why it is built this way

- **It compares answers, not tables.** `Compare` looks at what each system tells a reader: title, date, access and file checksum. It knows no loading rule, so a wrong rule cannot hide its own mistakes. A fault outside these fields stays unseen.
- **A fix is measured before it is offered.** `Advisor` tries each single rule change on every record. "Every year is 19xx" repairs 11 of 17 wrong dates. Opening every 75-year record repairs 4 and wrongly opens 6, so the button for harmless rules leaves it out. It does not try two changes together.
- **The last check happens while edits are paused.** The switch carries over late edits, compares every record again, and only then changes who answers. The pause grows with the series.
- **Going back waits for the last edit.** An edit in the new system and the note that the old one needs it are saved in one transaction. The way back stays shut while a note is open or the old system takes no edits. This covers edits made through the desk only.
- **Old damage is not migration damage.** Files that already failed their checksum need a decision with a reason. Accepting it does not hide a second change. Two exports alone cannot show this difference.

![An edit the old system cannot store blocks the way back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/record-series-switch-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Angular app] -->|X-Workspace key| A[Spring Boot API]
  A --> D[Desk: routes edits, copies, switches]
  D --> O[(Old system, H2)]
  O -->|batches of 40| L[Loader and rules] --> N[(New system, H2)]
  N -->|outbox: edits written back| O
  D --> C[Compare and Advisor]
  O --> C
  N --> C
```

## Stack

| Layer | Choice |
|---|---|
| Front end | Angular, TypeScript |
| Back end | Java 21, Spring Boot 3.5, Spring `JdbcClient`, Commons CSV |
| Data | Two separate H2 databases in memory |
| Tests | JUnit, Vitest, axe-core |

## Run it

Needs Docker.

```bash
docker build -t record-series-switch-desk .
docker run -p 8080:8080 record-series-switch-desk
```

The tests need Java 21, Gradle 8 and Node 22:

```bash
gradle test
cd web && npm ci && npm test
```

## Technical details

- **Privacy:** no sign-in. Each browser gets its own sample. Exports are not stored.
- **Restart:** the browser keeps your list of actions. If the server lost the sample, it is built again and your steps are repeated.
- **Limits:** exports up to 5,000 records and 2 MB per request, 200 actions per sample, 12 samples in memory at once.
- **Accessibility:** a test runs axe-core on the main screen's markup for WCAG 2.1 A and AA, without colour contrast. It is not a Section 508 audit.
- **Tests:** planted faults, the stopped copy, the refused switch, the refused ways back, and four people editing during repeated switches.
- **Not included:** roles, retiring the old system, real file storage and very large series.
