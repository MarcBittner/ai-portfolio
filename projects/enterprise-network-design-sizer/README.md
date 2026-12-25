# Network Design Sizer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://enterprise-network-design-sizer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A sales engineer must turn a first call's notes and floor list into a network quote. This app lists what the customer needs, sizes the equipment and says whether
the design passes its checks.

**Live demo: [enterprise-network-design-sizer.demo.tanglement.ai](https://enterprise-network-design-sizer.demo.tanglement.ai)**

The three customers and all prices are invented.

![A design marked ready to quote, with its checks and bill of materials](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enterprise-network-design-sizer/docs/main.webp)

## Try it

1. With Cedar Point Advisory selected, press **Analyze**. You see requirements, risks and product feedback, each with an owner and a note number.
2. Press **Model second opinion**. With a model server that returns a usable answer, you see its pick of the customer's main problem and whether it matches the count. With no server set, the page says so.
3. Press **Generate design**. It reads READY TO QUOTE, with 18 access points, 8 access switches and a hardware total of $73,380.
4. Return to the **Discovery** tab, pick Bluff Street Clinics and press **Generate design**. It is BLOCKED because the two clinics' address ranges overlap.
5. Press **Apply fix and regenerate**. One clinic is renumbered and the design reads READY TO QUOTE.

## Screens

| Screen | What it does |
|---|---|
| Discovery | Call notes and floors, the items found in the notes, and the model's opinion |
| Design and quote | Checks, bill of materials, sizing by floor, summary, address table and configuration text |
| Eval | Runs the offline tests of the checks, the note reading and the sizing |
| Assumptions | The planning rules behind the numbers |

## How the AI is kept honest

- **Code decides the design.** A model only words the quote summary and gives a second opinion. Items come from phrase matching, at the first note line that matches, so a need worded another way is missed.
- **The summary's digits are checked.** A reply with a digit group that is not in the computed facts, or over 500 characters, gives way to a fixed template. Commas and points split a number, so a new decimal made of known digits passes and a correct "73,380" is rejected. Numbers in words and misused numbers pass too. The line under a rejected summary still starts with "Written by the model".
- **The opinion is held to five problem types.** A model's answer is rejected if it holds none of their ids, after spaces and hyphens are read as underscores. The app takes the first type in its own list that the reply mentions, so "not reliability" counts as reliability.
- **A failed check marks the design blocked.** There are seven checks, and the materials list is still shown. They mostly test the sizing code's own output, so with the built-in data the address check is the one that fails. The sign-in check, run when the notes ask for 802.1X, counts RADIUS servers without testing the fallback.
- **The proposed fix moves the site that can move.** The locked clinic keeps its subnet. This holds for the button: the API also accepts a new subnet for the locked one.

![A blocked two-site design with its cause and proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/enterprise-network-design-sizer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[Invented notes and floors] --> E[Phrase rules]
  A --> E
  D --> S[Sizing and addressing]
  E --> S
  A --> S
  S --> C[Configuration text]
  S --> V[Checks]
  C --> V
  A -->|notes or facts| M[Model server, optional]
  M --> G[Reply checks]
  G --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page |
| State | Built per request, not stored |
| AI | An optional model server, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/enterprise-network-design-sizer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m sizer.evaluate
uvicorn sizer.api:app --port 8080
```

For model text, set `LLM_GATEWAY_URL` to the base address of a server that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Sizing:** access points per floor are the larger of the coverage need and the client count need. Switches are the cheapest of three models that fits the ports plus 25% spare and keeps power draw within 90% of the budget.
- **Network sketch:** two border switches per site, joined in an EVPN-VXLAN design. The configuration is illustrative text and was not run on hardware.
- **Privacy:** there is no sign-in. The model receives the invented notes or the design totals, plus a caller address that a request header can override.
- **Model failures:** with no server, an unreachable one, an HTTP error or a web page in reply, the built-in text is used. Some malformed replies, such as an empty answer list, cause a server error.
- **Eval:** 10 labelled note lines, three unchanged designs, 23 planted defects, hand-worked access point counts for seven floors, and the fix applied to the blocked design. The planted defects test the checks, not whether the planning rules are right.
- **Tests:** 28, run with pytest.
- **Not included:** a site survey or device contact.
