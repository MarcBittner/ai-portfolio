# Factory Chat Spec Release

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://factory-chat-spec-release-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A client approves a sample. Days later the factory mentions a change in a Chinese chat message, nobody carries it over, and the whole order is made wrong. This desk reads the conversation in Chinese and English and compares three things: what the client approved, what the factory last said, and what the ERP holds. The bulk order goes out only when they agree.

**Live demo: [factory-chat-spec-release-demo.tanglement.dev](https://factory-chat-spec-release-demo.tanglement.dev)**

All items, messages and prices are invented.

![A necklace order on hold, because the factory made the plating thinner after the sample was approved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/factory-chat-spec-release/docs/screenshot.png)

## Try it

1. The necklace **NK-2041** opens on **Do not start bulk**. The client approved 1 µm plating. The factory's later message says 0.5 微米. A Chinese message to the factory is ready to copy.
2. Press **Add sample factory reply**. The factory writes 应该可以, "should be possible". That is not a firm yes, so the order stays on hold.
3. Press it again. Now the factory confirms, and adds ¥1.50. The price is ¥23.00, over the limit of ¥22.50. Press **Accept ¥23.00 per pc**, or raise **Price limit (¥)**.
4. Under **Test a failure** choose **ERP saves, but its answer is lost**, then press **Update ERP and release**. Press **Check and finish**. The **ERP log** shows one save, and the bulk order sheet appears in both languages.
5. Open **TB-0500**, press **Update ERP and release**, then **Add sample factory reply**. The steel changes after release, and the desk says to stop the factory.

## What it does

| Part | What it does |
|---|---|
| Spec table | Each spec with the approved value, the factory's last word, the ERP value and the result |
| What was said about | The messages behind a result, with the exact words marked, and a way to set aside a wrong reading |
| Messages | Chinese for the factory, English for the client, one numbered point for each open spec |
| Add the reply | Takes any pasted reply and checks everything again |
| ERP update | Only the fields that differ, each with the words that justify it |
| Check your own item | Takes a pasted conversation and ERP record |

The whole screen switches between **English** and **中文**.

## How the AI is kept honest

- **A model can hold an order, never release it.** Rules read every message first. A reading that only the model found stops the order until a person confirms it.
- **Every model reading is checked.** Its quote must be in the message word for word, the number must be in the quote, and the unit must fit the field.
- **Unclear stays unclear.** 1U of plating is one micro-inch to a plater and is often read as one micron. 只 is one earring, 对 is a pair. A bare U, a range, or a price without a basis for a pair is asked back, not guessed.
- **Nothing is dropped in silence.** If a message after the sample holds a number or a change the rules cannot place, a person has to read it.
- **Drafts cannot leak or drift.** Model wording is thrown away if it loses a value, adds a number, or tells the client about price. The standard wording is used, and the screen says which one you see.

![The messages behind a result, with the approved value and the factory's last word marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/factory-chat-spec-release/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, work kept in the browser tab] -->|messages and decisions| A[FastAPI]
  A --> R[Rule reader, Chinese and English] --> S[Three-way comparison and release gate]
  S --> B
  S --> D[Message templates] --> B
  A -->|if LLM_GATEWAY_URL is set| M[Language model] --> C[Quote, number and wording checks] --> B
  S -->|only when nothing is open| E[(ERP stand-in, SQLite in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Front end | TypeScript, React 18, Vite |
| ERP stand-in | SQLite in memory, with record versions and request keys |
| AI | Any OpenAI-compatible endpoint, optional |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t factory-chat-spec-release .
docker run -p 8080:8080 factory-chat-spec-release
```

Add `-e LLM_GATEWAY_URL=https://your-endpoint` to connect a model.

## Technical details

- **Privacy:** conversations stay in the browser tab. The server keeps only a copy of the ERP record for each tab, in memory. With a model connected, messages and drafts go to that endpoint, with a hash of the visitor's network address. Phone numbers, mail addresses and WeChat names in messages are masked.
- **The approved value:** the last firm value when the approved sample was sent, unless the client later agrees to another. Only the client's own message counts as approval.
- **Tolerances:** chain length 3 mm, stone size 0.2 mm, weight 5%, capacity 2%. Thicker plating passes, thinner does not. See `fields.py`.
- **ERP writes:** a write names the version it was based on, so a colleague's edit is never overwritten. The same change has the same request key, so a retry cannot write twice.
- **Limits:** 13 spec fields. Colour, packaging and drawings are not read. Prices must be in yuan with tax. The rules know common trade wording only. Up to 12 items in a tab.
- **Tests:** units and wording worked out by hand, replies that sound like yes but are not, complaints that name a value, false model readings, a lost ERP answer, a restart, and many tabs at once.
- **Not included:** sign-in, a real ERP connection, sending messages, reading images or voice.
