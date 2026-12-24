# Toll meter for AI crawlers

[![Live demo](https://img.shields.io/badge/demo-live-brightgreen)](https://ai-crawler-toll-meter.demo.tanglement.ai)
[![Projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Programs that collect web pages for AI systems can read a publisher's articles without paying. This gate sits in front of a site. Visitors that do not look like bots read free, crawlers with an agreement pay per page, and the gate spots a retried request.

**Live demo: [ai-crawler-toll-meter.demo.tanglement.ai](https://ai-crawler-toll-meter.demo.tanglement.ai)**

All crawlers, addresses and prices are invented. No money moves.

![A request sent to the gate and the usage ledger it feeds](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-crawler-toll-meter/docs/main.webp)

## Try it

1. Press **Paid crawler reads a story**, then **Same request, retried**. The first is charged. The retry is served and charged nothing.
2. Press **Impostor using its name**: HTTP 403. Press **Shopping agent, no agreement**: HTTP 402, payment required.
3. Press **Classify it**, then **Approve and start billing**, then **Send its request again**. With no model configured, the new bot is then charged.
4. Press **Run the storm**. 8,000 reads plus retries give 8,000 records.
5. Press **Run the eval**. Each kind of request shows how many got the right status and charge.

## What it does

| Part | What it shows |
|---|---|
| Send a request to the edge | The decision, the status code and the charge |
| Usage ledger | Billable reads, the amount to invoice and retries charged nothing |
| A bot nobody has seen before | A proposed use, its quoted evidence and an approve button |
| Retry storm | Records written and what billing each attempt would have cost |
| Labelled requests | A table of the kinds of request and the results |
| Price list | A price for each section of the site and each use |

## How the AI is kept honest

- **A model proposes a use and a person approves.** The model reads an unknown bot's user agent. Approval adds the bot's name to the registry. Names match as part of a user agent, and there is no sign-in.
- **A model's quote is checked for a paid use.** It must appear in the user agent, ignoring case. The check does not test that the quote supports the use.
- **Rules answer when the model does not.** Without a gateway, or when the reply fails the check, keyword rules make the proposal and the page says so.
- **A name alone is not trusted.** A listed crawler must also come from its own address range. A non-empty user agent with no listed name or bot word counts as a person, so a disguised crawler reads free.
- **A retry of a paid page adds no record.** This holds while the session is in memory. The same crawler and id for a different paid path is refused with a 409. Query strings do not count on `/site/`.

![A proposed use for a new bot with its quoted evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-crawler-toll-meter/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Caller[Page or curl] --> API[Go HTTP server]
  API --> Gate[Identify and price]
  Gate --> Ledger[(Ledger in memory)]
  API --> Classify[Classifier and quote check]
  Classify --> Gateway[Optional model gateway]
```

## Stack

| Part | Choice |
|---|---|
| Server | Go 1.22 standard library |
| Page | One embedded HTML file |
| Model | The one behind `LLM_GATEWAY_URL` |
| State | In memory |

## Run it

You need Go 1.22 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/ai-crawler-toll-meter
go test ./...
go run ./cmd/tollmeter eval
go run ./cmd/tollmeter
```

Then open http://localhost:8080. The gate also answers real requests under `/site/`:

```bash
curl -i localhost:8080/site/news/story
curl -i -A ExampleTrainBot/1.0 localhost:8080/site/news/story
```

The first returns 402 with a price. The second returns 403 for the wrong address.

## Technical details

- **Privacy:** with a gateway set, the unknown bot's user agent is sent to it, with an address in an `x-visitor-id` header, taken as described below.
- **Address:** `/site/` trusts the end of the first `X-Forwarded-For` header line, so it needs a reverse proxy in front. Run directly, a caller can set that header and pose as a crawler.
- **Approval:** approval adds an entry for the address sent with the request. Only the first entry for a name is used.
- **Money:** prices are whole millionths of a dollar. Pages outside the three priced sections have no price.
- **Ledger:** 500 records for each page visitor's session and 500 for `/site/`. A restart empties it. Page sessions are also wiped when a new one arrives past 300.
- **Not included:** real crawler address lists, payment, sign-in or a database.
