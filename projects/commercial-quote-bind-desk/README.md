# Quote and bind desk for small business insurance

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://commercial-quote-bind-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D)
![Rails 8.1](https://img.shields.io/badge/Rails-8.1-CC0000)
![SQLite](https://img.shields.io/badge/SQLite-003B57)

An insurance agent needs a liability policy for a small business. The desk reads what the
business does, picks its class, asks each carrier for a price and binds the one the agent
chooses. An AI may make that pick, and code checks it before anything is priced.

**Live demo: [commercial-quote-bind-desk.demo.tanglement.ai](https://commercial-quote-bind-desk.demo.tanglement.ai)**

All businesses, carriers, rates and guidelines are invented.

![A bakery's classification and three carrier answers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commercial-quote-bind-desk/docs/main.webp)

## Try it

1. Press **Get quotes** with the bakery sample already filled in. When the pick passes its checks, two carriers give a price and one declines with a reason. Open **How this was rated** to see the arithmetic.
2. Press **Bind policy** under a price. A policy number appears near the top.
3. Press **New quote**, then **Vague description**, then **Get quotes**. The pick is marked **Needs an agent** and nothing is priced. Choose **IT consulting** under **Agent's class** and press **Confirm class and price**.
4. Press **New quote**, tick **Simulate a model that invents a guideline** and press **Get quotes**. The made-up guideline is flagged and no carrier prices the business.
5. Press **AI components** to see the three states a classification card can be in.

## Screens

| Screen | What it does |
|---|---|
| New quote | Takes the business details, offers three samples and lists recent submissions |
| Quote page | Shows the classification, the steps taken and, once priced, each carrier's price or reason for declining |
| AI components | Shows the classification card as checked, needs an agent and rejected |

## How the AI is kept honest

- **The pick is checked before pricing.** The class must be one the desk writes. The description needs two words linked to it. The cited guideline must have been retrieved, be for that class and contain the quoted text. Two words can be there while the pick is wrong: a firm that washes bread and cake ovens passes as a bakery.
- **A doubtful pick waits for a person.** The agent chooses a class and only then are prices made. The choice is not checked against the description, and there is no sign-in.
- **Prices come from code and a rate table.** Carrier rates, state factors and minimum premiums are in `config/catalog.yml`, other factors are in the code, and the page shows the lines that change the price. The class picked still decides which rate is used.
- **A repeated bind with the same key returns the same policy.** The `Idempotency-Key` is saved with the policy, and a key that has bound one quote is refused for another. Policies are lost when the app is set up again.
- **A failed model call can hand over to a keyword reader.** An error status does so. Some other failures are not handled and end in a server error.

![A made-up guideline flagged, with nothing priced](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commercial-quote-bind-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web pages] --> W[Quote workflow]
  J[JSON API] --> W
  W --> R[Guideline search]
  W --> M[Model or keyword reader]
  M --> V[Proposal checks]
  V --> P[Rating per carrier]
  P --> D[(SQLite)]
  U --> B[Binder]
  J --> B --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Ruby, Rails 8.1, Puma |
| Data | SQLite |
| UI | ERB views with ViewComponent cards |
| AI | An OpenAI-compatible endpoint named by `LLM_GATEWAY_URL`, or a keyword reader |
| Search | TF-IDF word vectors held in memory |
| Tests | Minitest |

## Run it

Set up with Ruby 3.3. The page is then at http://localhost:8080.

```bash
cd projects/commercial-quote-bind-desk
bundle install
bin/rails db:schema:load
bin/rails test
bin/rails server -p 8080
```

`LLM_GATEWAY_KEY` and `LLM_MODEL` set the key and model name for your endpoint. Without `LLM_GATEWAY_URL` a built-in keyword reader is used.

## Technical details

- **API:** `POST /api/v1/submissions`, `GET /api/v1/submissions/:id`, `PUT /api/v1/submissions/:id/classification` and `POST /api/v1/quotes/:id/bind`. It uses the same workflow and binding code as the pages.
- **What the model sees:** instructions, the class list, the description and the retrieved guidelines. The business name field is not sent, but a name typed into the description is.
- **Privacy:** visitors share one database, and the front page lists recent submissions by business name. Do not enter a real business.
- **Rules:** a carrier can decline for a class or state it does not write, more than 2 prior claims, revenue above $5,000,000, or a roofer with under 3 years. The form itself refuses some states and very high revenue.
- **Binding limits:** a bound submission cannot be bound again or reclassified, and a quote expires after 30 days.
- **Tests:** rating, the checks, the fallback, the API with retried binds and the web flow.
- **Not included:** sign-in, payments and real carrier connections.
