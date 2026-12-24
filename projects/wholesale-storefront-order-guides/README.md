# Wholesale Storefront with Order Guides

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wholesale-storefront-order-guides.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Kitchens reorder much the same goods each week, often in a hurry and in their own words. This app
gives each kitchen a list of what it usually buys, fills the gaps in one press, and turns a quick
note such as "2 tomatos, gloves" into order lines.

**Live demo: [wholesale-storefront-order-guides.demo.tanglement.ai](https://wholesale-storefront-order-guides.demo.tanglement.ai)**

All kitchens, products, prices and orders are invented. The card payment is simulated.

![The order guide and a filled cart](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wholesale-storefront-order-guides/docs/main.webp)

## Try it

1. Press **Fill to par**. The cart gets five products, in the amounts needed to bring each back to its target stock. The total is $656.30.
2. Under **2. Find a product**, search for `evoo` or `taters`. Olive oil and potatoes come up, although neither word is a product name.
3. Under **3. Tell the assistant what you need**, press **Read it** on the sample note. Two words are clear and are matched by rules. Two fit several products, so the model picks one, or you do.
4. Press **Check out**, then **Press it twice**. The second press shows the same order number and says there was no second charge.
5. Change a quantity, type `4000000000000002` as the card and press **Check out**. The card is declined, nothing is charged, and the cart stays.

## What it does

| Part | What it does |
|---|---|
| Order guide | Lists the usual goods for the chosen kitchen, with stock, target and what is short |
| Find a product | Searches 30 products and copes with kitchen slang and common typing errors |
| Tell the assistant | Reads a note and suggests a product and amount for each part of it |
| Barcode scanner | Finds a product by the number on its case |
| Cart | Prices the order, applies the offers and takes the simulated payment |

## How the AI is kept honest

- **The model only picks from a short list.** It gets the phrase and up to four products, and answers with a number. A number that is not on the list is dropped, and you are asked to choose. It can still pick the wrong product from the list, so read the line before you add it.
- **Clear matches do not use the model.** If one product scores well ahead of the next, rules pick it. The score compares words and spelling, so a new slang word can miss or match badly.
- **A suggestion is not in the cart until you press Add to cart.** The price then comes from the catalog, and a price sent by the browser is ignored.
- **The same order key gives one order.** Pressing twice returns the first order. Two presses at the same instant can both reach the payment check, which would matter with real cards. The app remembers the last 500 orders in memory, so a restart forgets them.
- **The app works without a model.** Unclear phrases show the possible products as buttons, and you pick.

![The assistant's reading of a note, with choices left to the buyer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wholesale-storefront-order-guides/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Order guide]
  A --> S[Product search]
  N[Note] --> S
  S -->|unclear phrase| M[Model gateway]
  M --> V[List check] --> B
  A --> C[Cart prices]
  C --> P[Simulated payment]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One static HTML file |
| Data | Product list in Python, orders in memory, no database |
| AI | A language model behind the address in `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. A model is optional.

```bash
pip install -e ".[dev]"
export LLM_GATEWAY_URL=...   # optional, address of a model gateway
uvicorn storefront.api:app --port 8080
```

Leave the export line out to run without a model. Open port 8080 on your machine. Run the tests with `pytest -q`.

## Technical details

- **Prices:** 8% off five or more cases of one item, $25 off when one category reaches $300, and 5% off with the code `WELCOME5`. Orders under $150 pay a $15 fee. Amounts are kept in whole cents.
- **Known fault:** a new order key is made when the cart changes, but not when only the card or the promo code changes. Checking out again after such a change returns the earlier order at its old total.
- **Privacy:** there is no login. An unclear phrase goes to the model gateway with the visitor's network address. The order keeps the last four digits of the card. Use only the test numbers shown on the page.
- **Limits:** a note is read up to 12 lines, and the model is asked at most three times per note. A cart holds 60 lines.
- **Tests:** 12 tests cover search, the order guide, prices, payment, the scanner and the model's answers. They pass.
- **Not included:** real payment, live stock, delivery dates, user accounts and lasting storage.
