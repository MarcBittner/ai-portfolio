# Factory Chat Spec Release

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://factory-chat-spec-release-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A client approves a sample. Days later the factory mentions a change in a Chinese chat message, and the whole order is made wrong. For sourcing teams, this desk compares what the client approved, what the factory last said and what the ERP holds. The order is released when nothing is open.

**Live demo: [factory-chat-spec-release-demo.tanglement.dev](https://factory-chat-spec-release-demo.tanglement.dev)**

All items, messages and prices are invented.

![A necklace order on hold, because the factory made the plating thinner after the sample was approved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/factory-chat-spec-release/docs/screenshot.png)

## Try it

1. The necklace **NK-2041** opens on **Do not start bulk**. The client approved 1 µm plating. The factory's later message says 0.5 微米.
2. Press **Add sample factory reply**. The factory writes 应该可以, "should be possible". That is no firm yes: still on hold.
3. Press it again. The factory confirms, but adds ¥1.50. The price is now ¥23.00, over the limit of ¥22.50. Press **Accept**, or raise **Price limit (¥)**.
4. Under **Test a failure** choose **ERP saves, but its answer is lost**, then press **Update ERP and release**. Press **Check and finish**. The **ERP log** shows one save, and the bilingual order sheet appears.
5. Open **TB-0500**, press **Update ERP and release**, then **Add sample factory reply**. The steel changed after release: stop. Paste 确认316L不锈钢，费用另计 ("316L confirmed, cost is extra") and press **Read this reply**. A yes with a catch: the order stays stopped.

## What it does

| Part | What it does |
|---|---|
| Spec table | Approved value, factory's last word, ERP value and result for each spec |
| What was said about | The messages behind a result. A wrong reading can be set aside |
| Message to the factory | Chinese for the factory, English for the client, a point for each open spec |
| Add the reply | Checks the order again with a pasted reply. **Undo last step** takes it back |
| ERP update | The fields that differ, each with the words that justify it |
| Check your own item | Your conversation and ERP record |

The screen switches between **English** and **中文**; the ERP log stays in English.

## How the AI is kept honest

- **A yes counts only if the rules know the words around it.** Otherwise a person has to read the message first. This covers sample approvals, agreements and later messages. The rules can still misjudge words they know.
- **A model's reading waits for a person.** Rules read first. A value only the model found holds the order until someone confirms it, or a later message settles that spec.
- **Model readings are checked first.** The quote must be in the message, the number in the quote, and the unit one the field uses. The meaning is left to the person.
- **Unclear stays unclear.** 1U of plating is one micro-inch to a plater, but buyers may read one micron. A bare U, a range, or an earring price without 只 (single) or 对 (pair) is asked back. Other slang may be missed.
- **Model wording can be thrown away.** It goes if it loses a value, adds a number, or mentions price to the client. The screen then shows the standard wording. Tone is not checked.

![A yes with a catch: the factory confirms the steel, but adds words about cost that a person has to read](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/factory-chat-spec-release/docs/detail.png)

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
| ERP stand-in | SQLite in memory |
| AI | Optional OpenAI-compatible gateway that picks the model and needs no key |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t factory-chat-spec-release .
docker run -p 8080:8080 factory-chat-spec-release
```

Open http://localhost:8080. `LLM_GATEWAY_URL` connects a model.

## Technical details

- **Privacy:** conversations stay in the browser tab. The server keeps a copy of each tab's ERP record in memory. A connected model gets messages, drafts and a hash of the visitor's network address. Phone numbers, mail addresses and WeChat names it recognises are masked.
- **The approved value:** the last firm value when the approved sample was sent, or one the client agrees to later. Only the client's own message approves a sample.
- **Tolerances:** chain length 3 mm, stone size 0.2 mm, weight 5%, capacity 2%. Thicker plating passes.
- **ERP writes:** a write names the version it was based on, so it cannot overwrite a colleague's edit. A retry has the same request key and is not saved twice.
- **Limits:** 13 spec fields, 12 items in a tab. Colour, packaging and drawings are not read. Prices are in yuan with tax.
- **Tests:** false yeses, false model readings, a lost ERP answer, a restart, many tabs.
- **Not included:** sign-in, a real ERP, sending messages, images or voice.
