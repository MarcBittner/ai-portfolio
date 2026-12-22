# commercial-quote-bind-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://commercial-quote-bind-desk-demo.tanglement.dev

![quote screen for a bakery with three carrier answers](docs/screenshot.png)

An insurance agent needs a general liability policy for a small business. The desk reads the business description, picks what kind of business it is, gets a price from each carrier and binds the one the agent chooses. An AI picks the kind of business, and nothing is priced until that pick has been checked. All businesses, carriers, rates and guidelines are invented.

## Try it

1. Press **Get quotes** with the bakery sample already filled in. Two carriers quote and one declines with a reason. Open **How this was rated** to see the arithmetic.
2. Press **Bind policy** on a quote. A policy number appears at the top.
3. Press **New quote**, then **Vague description**, then **Get quotes**. The pick is marked **Needs an agent** and nothing is priced. Choose **IT consulting** under **Agent's class** and press **Confirm class and price**.
4. Press **New quote**, tick **Simulate a model that invents a guideline** and press **Get quotes**. The invented guideline is caught and no carrier sees the business.
5. Press **AI components** to see each state the classification card can be in.

## Why it is built this way

- The model only proposes. Code checks that the class exists, finds at least two words in the description that point to it, and checks that the cited guideline says what was quoted. A person settles the rest.
- Price and appetite are plain code and data. A rating has to be explainable line by line, and a new carrier is a few lines of configuration.
- Binding takes an `Idempotency-Key`. A retried request returns the same policy instead of creating a second one.
- The web pages and the JSON API call the same services, so both follow the same rules.

## Technical details

- Ruby on Rails 8.1, SQLite, ViewComponent for the AI result cards.
- REST API: `POST /api/v1/submissions`, `GET /api/v1/submissions/:id`, `PUT /api/v1/submissions/:id/classification`, `POST /api/v1/quotes/:id/bind` with an `Idempotency-Key` header.
- Retrieval ranks carrier guidelines by TF-IDF word vectors held in memory.
- Without `LLM_GATEWAY_URL` a keyword reader proposes the class, and the screen says so. With it, any OpenAI-compatible model does, under the same checks, and the keyword reader takes over if the model does not answer.
- Tests (minitest, run in CI): rating arithmetic and declines, the answer checks, the fallback, the API including retried binds, and the web flow.
- Not included: sign-in, neural embeddings or a vector database, payments, real carrier connections. Data resets on restart and visitors share it.

```sh
docker build -t quote-bind . && docker run -p 8080:8080 quote-bind
```

```sh
curl -s localhost:8080/api/v1/submissions -H 'content-type: application/json' -d '{"submission":{"business_name":"Maple Street Bakery","description":"Bakery selling bread and cakes","state":"OH","annual_revenue":420000,"years_in_business":6,"prior_claims":0}}'
```
