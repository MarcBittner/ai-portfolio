# Court cutover desk: check data, rule and notice before going live

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://court-cutover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-ED8B00)
![Groovy 4](https://img.shields.io/badge/Groovy-4-4298B8)
![Apache Velocity 2.4](https://img.shields.io/badge/Apache_Velocity-2.4-D22128)
![H2](https://img.shields.io/badge/H2-09476B)

A court is replacing its old case management system. Before the switch, staff need to know
whether cases and money came across, whether legal dates are set in time, and whether printed
notices are right. This demo runs those three checks for a small municipal court.

**Live demo: [court-cutover-desk.demo.tanglement.ai](https://court-cutover-desk.demo.tanglement.ai)**

The court, the names, the cases and the amounts are invented.

![The data conversion checks with the load blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/court-cutover-desk/docs/main.webp)

## Try it

1. Look under "Legacy data conversion". The banner says the load is blocked by 4 discrepancies. Open **Query and sample rows** under a check to see its SQL and sample rows.
2. Under "Hearing notice", the notice for case `M26-0017` is refused, because its old charge code has no statute yet.
3. Press **Add SPD-OLD to crosswalk**, **Merge identical copies**, **Hold for clerk** and **Hold payments**. The banner turns to "Ready to load", and the notice now prints.
4. Set **Days to arraignment, released** to `60` and press **Run test plan**. It shows "2 of 5 tests pass", with the late cases marked.
5. Type `M26-0037` in **Case number** and press **Generate notice**. It is held, because there is no mailing address.

## What it does

| Part | What it does |
|---|---|
| Legacy data conversion | Runs five SQL checks on the old export and offers a fix for four of them |
| Workflow rule | Runs a Groovy rule against a test plan of five cases, with two settings you can change |
| Hearing notice | Fills a Velocity template for a case number, or says why it will not |

## Why it is built this way

- **The checks are plain SQL you can read.** Each shows its query and up to 5 of the rows it found. They look for five known faults, so a different fault passes unseen.
- **A person picks each fix.** Until the four blocking faults are fixed, the page says the load is blocked. There is one fix on offer per blocking fault, and no load step behind the banner.
- **Totals are written as equations.** The page shows rows to load, merged and held. The duplicate balance is worked out as what is left over, so the balance line cannot show a lost cent.
- **The notice refuses four cases.** An unknown case number, a held case, a charge with no statute and an empty address get a reason instead of a notice. It does not check the other faults, so a notice can print while the load is blocked.
- **Visitors change two numbers, not the rule.** The test plan marks late dates and wrong dockets. It does not mark a date that is too early, and the notice keeps the shipped settings of 2 and 30 days.

![The test plan with late arraignment dates marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/court-cutover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> W[JDK HTTP server]
  W --> C[Conversion checks]
  C --> D[(H2 in memory)]
  E[Generated legacy export] --> C
  W --> R[Groovy rule and test plan]
  W --> N[Velocity notice]
  N --> C
  N --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Java 21, the HTTP server built into the JDK, Jackson for JSON |
| Data | H2 in memory, in SQL Server compatibility mode |
| Rule and notice | Groovy 4 script, Apache Velocity 2.4 template |
| Page | One static HTML file |
| Tests | JUnit |

## Run it

Needs JDK 21 and Gradle. The page is then at http://localhost:8080, unless `PORT` is set.

```bash
cd projects/court-cutover-desk
gradle test jar
java -jar build/libs/app.jar
```

## Technical details

- **Privacy:** there is no sign-in. The fixes you pick are held in the page, so reloading starts over.
- **Data:** the export is generated in code, the same way each time: 243 case rows and 94 payments with planted faults. It is not a real export.
- **Database:** each data or notice request builds it again. H2 only imitates SQL Server, and neither SQL Server nor Oracle is used.
- **Merging:** rows are copies when case number, defendant, charge, filing date, address and balance match. The disposed date is not compared.
- **Dates:** a weekend date moves to the next weekday. Holidays are not considered.
- **Rule settings:** the server takes whole numbers from 0 to 365. On the page a blank box is sent as 0.
- **Changing the rule or notice:** both are files packed into the jar, so a change needs a rebuild.
- **Tests:** seven JUnit tests cover the planted faults, the totals, the test plan, three of the notice refusals and the server.
- **Not included:** writing to a target system, user permissions, reports, and a check for cases already disposed before a notice.
