# Deposition Exhibit Room

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deposition-exhibit-room-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![Hotwire](https://img.shields.io/badge/Hotwire-Turbo_and_Stimulus-1f4b99)](https://hotwired.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

In a remote deposition, the lawyer asking questions has to put documents in front of a witness
who is somewhere else, and the court reporter has to know which document was which. This app
gives the attorney, the reporter and the witness a seat each, and keeps the exhibit numbers and
the record straight.

**Live demo: [deposition-exhibit-room-demo.tanglement.dev](https://deposition-exhibit-room-demo.tanglement.dev)**

The case, the people and the documents are invented.

![The attorney's seat: exhibit tray, shared screen showing a purchase order, and the record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deposition-exhibit-room/docs/room.webp)

## Try it

1. Press **Open a practice deposition**, then **Open the witness seat**. It opens in a new tab with nothing to see.
2. Back in the attorney tab, under **Purchase order 4471**, press **Mark**, then **Put on screen**. The witness tab shows the purchase order, stickered Exhibit 1.
3. Press **Next page**, or the right arrow key. The witness tab turns with you, and **Record** lists the page.
4. Open **Index of exhibits**. **Pages shown** reads "1, 2 of 2". Press **Download the record (CSV)** to take it with you.
5. Open **Search the production** and click **written notice of delay**. You get the matching pages with the words marked, and two timings.

## Screens

| Screen | What it does |
|---|---|
| Front page | Opens a practice deposition with its own three seat links |
| Attorney seat | Marks documents, puts one on screen, turns pages, takes it off |
| Court reporter seat | Marks exhibits and reads the index |
| Witness seat | Shows marked exhibits and the page on screen |
| Index of exhibits | Number, description, production numbers, time marked and pages shown |
| Search the production | Text search over 20,000 invented pages, timed with and without the index |

## Why it is built this way

- **A seat is its own link, so a witness cannot change the address into an attorney's.** Each seat has a separate random token. The limit: whoever holds a link holds that seat, since there are no sign-ins.
- **Sticker numbers are taken one at a time.** Marking locks the room row, and a unique index backs it, so two people marking together get different numbers. It holds inside one room.
- **A marked sticker and a record line are fixed in the database.** A trigger refuses an update, including raw SQL from the app. A database owner could remove the trigger.
- **The live channel sends a nudge, not documents.** After a change, Turbo tells each open seat to fetch its own page again and morph it in, so the witness's view is built by the witness's rules. It uses the in-memory adapter, which serves one server process.
- **Speed is measured, not claimed.** The search page asks PostgreSQL to time the same count with the text index and without it, on each visit. The numbers move with the machine's load.

![Search results with the matching words marked and the two timings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deposition-exhibit-room/docs/search.webp)

## Architecture

```mermaid
flowchart LR
  A[Attorney seat] --> C[Rails controllers]
  R[Reporter seat] --> C
  W[Witness seat] --> C
  C --> M[Room model: row lock and permissions]
  M --> P[(PostgreSQL: rooms, exhibits, events)]
  M -- refresh --> T[Turbo Stream over Action Cable]
  T --> A
  T --> R
  T --> W
  C --> S[(production pages: tsvector with GIN index)]
```

## Stack

| Part | Choice |
|---|---|
| Server | Ruby on Rails 8.1, Puma |
| Interface | Server-rendered views, Turbo, two Stimulus controllers |
| JavaScript delivery | Importmap, so there is no bundler or Node build |
| Assets | Propshaft digested file names, long cache lifetime, gzip through Rack::Deflater |
| Data | PostgreSQL: generated tsvector column, GIN index, triggers |
| Tests | Minitest against a real PostgreSQL |

## Run it

Needs Docker. From this folder:

```sh
docker build -t exhibit-room .
docker run --rm -p 8080:8080 exhibit-room
```

Then open http://localhost:8080. The container starts its own PostgreSQL and seeds the search pages.

## Technical details

- Data: `app/models/practice.rb` holds the five case documents. `app/models/production_page.rb` generates the 20,000 search pages with a fixed seed and plants a few phrases at set intervals.
- Privacy: nothing you do is tied to a name. Practice rooms older than six hours are deleted when the next one opens. A restart empties the database.
- Queries: the room page footer shows how many database queries it used. A test holds that count steady between one marked exhibit and five.
- Tests: `test/room_test.rb` covers numbering under five concurrent threads, the triggers, permissions and page bounds. `test/flow_test.rb` covers the seats, the index, the download and the search.
- Not included: video, audio, WebRTC, sign-in, file upload and PDF rendering. Documents are plain text pages.
