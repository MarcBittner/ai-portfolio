# Inspection Approval Call Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://inspection-approval-call-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)
![Symfony](https://img.shields.io/badge/Symfony-000000?logo=symfony&logoColor=white)

A car workshop has to phone a customer after an inspection to explain the findings and ask what
to repair. This app simulates that call: you type what the customer says, and it shows how each
reply is understood and what the agent answers. No phone call is made and no AI model is used.

**Live demo: [inspection-approval-call-desk-demo.tanglement.ai](https://inspection-approval-call-desk-demo.tanglement.ai)**

The customers, vehicles and prices are invented.

**Known fault:** a call in which the customer approves or declines a repair fails with a server error in this version. Questions, callbacks, opt-outs and calling hours work.

![A simulated call where the customer asks for the price of the tires](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inspection-approval-call-desk/docs/main.webp)

## Try it

Do the first three steps between 15:00 and 04:00 UTC. At other times it is too early or too late for the first customer, and the app does not place the call.

1. Keep the first repair order. Press **Clear**, press **How much is the tires one?** and press **Place the call**. The reply is marked as understood as question, and the agent names the price, 312 dollars, and the reason.
2. Press **Clear**, press **I am driving, call me back after 5.** and press **Place the call**. The outcome is "callback_requested".
3. Press **Clear**, press **STOP calling me.** and press **Place the call**. The outcome is "opted_out", and nothing is sent to the dealership system.
4. Tick **customer is at 2 a.m. local** and press **Place the call**. The outcome is "suppressed_quiet_hours", and there is no conversation.
5. Read **Production view** at the bottom. It counts your calls by outcome.

## What it does

| Part of the page | What it does |
|---|---|
| Pick a repair order | Two sample inspections with severity and price for each finding |
| What the customer says | One line per reply, or preset replies |
| Call | The conversation, how each reply was understood, the outcome and a simulated delay |
| Production view | Calls, outcomes, slowest-turn times and calls over the time budget |

## Why it is built this way

- **An opt-out is checked first.** "Yes but stop calling me" ends the call as an opt-out. The check looks for fixed words, so "quit phoning me" is not recognised. The opt-out is not stored either, and the next call to the same customer goes ahead.
- **A call outside 8:00 to 21:00 customer time is not placed.** The server works out the local hour before the conversation starts. It uses a fixed offset from UTC for each repair order, so it ignores daylight saving time. The page says that a text is queued, but the app has no text queue.
- **Replies are read by ordered rules.** You can read the rules in `Intent.php`: opt-out, callback, question, decline, then approve. Plain rules miss meaning. "Do not do it" is read as an approval, which is the wrong way round.
- **Each finished call is recorded with its slowest turn.** A turn over 1200 ms is counted as over budget. The delays are calculated from the text of the reply. They are not measurements of a voice system.

![A customer who says stop, and the call that ends with nothing approved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inspection-approval-call-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] -->|replies| A[App.php routes]
  A --> E[CallEngine]
  E --> I[Intent rules]
  E --> Q[Calling hours check]
  E --> D[(Call records)]
  E -.->|fails in this version| M[Dms write-back]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One page with its own script, served by `Page.php` |
| Service | PHP, Symfony HttpFoundation and Routing |
| Data | One `sqlite` file through PDO |
| Tests | PHPUnit |

## Run it

Needs Docker.

```bash
cd projects/inspection-approval-call-desk
docker build -t inspection-approval-call-desk .
docker run -p 8080:8080 inspection-approval-call-desk
```

Then open port 8080 on your machine. The image uses PHP 8.3. Without Docker you need PHP 8.2 or later and Composer. Run `composer install`, then start PHP's own web server with `-t public public/index.php`.

## Technical details

- **The fault:** `Dms.php` reads a column named `status` from the table `dms_writes`, and `Db.php` creates that table without it. The box **dealership API fails the first write** cannot show its retry until this is fixed.
- **Tests:** 5 of the 9 PHPUnit tests pass. Three fail on the missing column. One fails because its sample question takes 1196 ms and the test expects more than 1200.
- **Data:** calls are stored in one SQLite file. `MPI_DB` sets its place, and without it the file goes to the temporary folder. Visitors to the live demo share the counts.
- **Limits:** up to 12 replies per call and 300 characters per reply. A caller of the API can send its own `utc_hour`, so the calling hours are a demo rule and not a safeguard.
- **Not included:** sign-in, a phone line, speech recognition, text messages and a real dealership system.
