# Campaign Budget Move Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campaign-budget-move-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Java 21](https://img.shields.io/badge/Java-21-437291?logo=openjdk&logoColor=white)](https://openjdk.org/)
[![Spring Boot 3.5](https://img.shields.io/badge/Spring%20Boot-3.5-6DB33F?logo=springboot&logoColor=white)](https://spring.io/projects/spring-boot)

An ad campaign runs in several outside ad systems, all paid from one daily budget.
To give one system more money, you first take it from another, and that request can time out.
This desk raises the second system only with money the first one can no longer spend.

**Live demo: [campaign-budget-move-desk-demo.tanglement.dev](https://campaign-budget-move-desk-demo.tanglement.dev)**

The campaign, the channels and the amounts are invented.

![A lowered channel that did not answer, and the most each channel can still bill](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-budget-move-desk/docs/screenshot.png)

## Try it

1. Press **Plan the move**. It is noon, and 1,500 zł should go from Search to Marketplace. The desk shows its plan next to the shortcut of sending both changes at once.
2. Press **Start the move**. The request to Search gets lost. Its cap is now the old one or the new one, so the desk counts the larger one.
3. Press the button that asks Search again. Search says yes, but the money stays put: Search reports 20 minutes late, and may have spent it already.
4. Press **Run until the report is in**. At 12:20 the old cap stops counting, and Marketplace gets the rest.
5. Press **Run to the end of the day**. The bill is 9,579.67 zł of 10,000 zł. The shortcut would have billed 10,704.14 zł.

Under **Try your own** you can paste a spend report, enter your own budget and channels, or send a burst of events.

## What it does

| Part | What it does |
|---|---|
| Move form | Plans a move and chooses what goes wrong with the first request |
| The most that can be billed today | Adds the worst case of the channels and holds it against the budget |
| Channels | Cap, reported spend, worst case, and the reason for it |
| Paste a spend report | Books each event once, and names the lines it refuses |
| Use your own budget and channels | Two to four channels with their own delay and overrun |
| Test a burst of spend events | Books repeated events from four threads and checks the total |

## Why it is built this way

- **A timeout is not a no.** After a lost answer the desk keeps both caps, the old and the new, and counts the larger one. So it may hold back money that is free.
- **A yes is not enough.** Spend from before the change may still be on its way. The old cap counts until the reports of that channel pass the minute of the change. This trusts the delay you state for the channel.
- **An old request cannot undo a newer one.** Each request has a rising number. A copy that arrives late has a lower number, and the simulated ad system ignores it. A real one must do the same.
- **An event is booked once.** Two threads with the same event meet at the same lock, which covers the check and the sum together. The list of events lasts one day, in memory.
- **The promise is tried on days nobody chose.** A test runs 400 invented days with random channels and faults. In each one the bill stays within the budget. Another 400 add wrong pasted reports. The simulated ad systems keep to their stated overrun.

![The end of the day: this desk next to the shortcut](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-budget-move-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Page] -->|REST| A[Api]
  A --> R[Rooms: one day per visitor]
  R --> D[Day: the move and its rule]
  D --> C[Channel: caps that may still count]
  C --> L[SpendLedger: each event once]
  D -->|cap with a number| S[AdSystem: simulated]
  S -->|late reports| D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Java 21, Spring Boot 3.5 |
| State | In memory, with a hash map for primitive long values written for the ledger |
| Page | Plain JavaScript and CSS |
| Tests | JUnit, AssertJ, MockMvc |

## Run it

```bash
gradle test
gradle bootRun
```

Then open port 8080. With Docker:

```bash
docker build -t budget-move .
docker run --rm -p 8080:8080 -m 256m budget-move
```

## Technical details

- **The rule:** a channel's worst case is the highest cap that may still count, plus its overrun, or its reported spend if that is larger. A raise is sent only while the worst cases together fit the budget.
- **Money** is a whole number of grosze. The server holds no amount as a floating point number.
- **Time** moves only when you press a button. An open request is sent again after five minutes on that clock.
- **Late and wrong reports:** a correction is a new event with a minus. It lowers the booked spend, but frees no money to move. If a channel reports an event with another amount than the one booked, both count.
- **Not included:** connections to real ad systems, a sign-in, a database, and more than one campaign. The shortcut is a simulation of the same day with the same demand.
- **Limits:** 100 visitors at a time, one burst at a time, 200 kB for a request, 10,000 pasted lines for a day. The day unused for longest is dropped first, and a restart drops them all.
