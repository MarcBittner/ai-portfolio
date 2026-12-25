# Ask a made-up person's notes, and see the sources

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://persona-twin.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

Teams that want a chat assistant to speak for a person need it to stick to what that person
wrote and to show where each answer came from. This app lets you question four invented
characters, each answering from its own notes.

**Live demo: [persona-twin.demo.tanglement.ai](https://persona-twin.demo.tanglement.ai)**

The four characters and their documents are invented.

![A question to one twin, the answer and its source passage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/persona-twin/docs/main.webp)

## Try it

1. On **ask**, pick **Ada Quill**, type "What do you do in your writing routine?" and press "Ask Ada". An answer appears with its source passages underneath. A small model can take a while.
2. Ask "What is your favorite cryptocurrency exchange?". The notes do not cover it, and the answer should be marked as refused.
3. Open **chat**, type a question about the notes and press **Send**. An answer arrives.
4. Open **build** and paste "Mail jo@example.com or call 415-555-0100." into a document box. A count shows one email and one phone number to be hidden. You do not need to create the twin.

## Screens

| Screen | What it does |
|---|---|
| Ask | One question to one twin, with an answer and its passages |
| Chat | A back-and-forth conversation with one twin |
| Interview | One twin asks another questions |
| Build | Make your own twin from pasted or uploaded text |
| Routing console | Model settings for the server |

## How the AI is kept honest

- **A twin searches its own documents.** Both searches, by meaning vector and by keyword, are filtered to the chosen twin. The limit: a fact outside the passages it picks can be missed.
- **A listed source was really retrieved.** A cited passage id that was not in the retrieved set is dropped. The limit: nothing checks that the passage supports the answer, and with the gateway code may pick the source itself.
- **Documents are redacted before they are stored.** Patterns look for emails, card numbers, phone numbers and a few other forms. The limit: they miss some layouts, such as a phone number without separators. Document names, the twin's name, tagline, bio and voice notes are not redacted.
- **Offline, the stand-in judges by shared words.** It works from word overlap, not meaning. The limit: shared words are not proof, so "How many tomato seedlings did you repot on Mars?" gets the garden notes back.

![A question outside the notes, marked as refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/persona-twin/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React app] --> A[FastAPI]
  A --> R[Vector and keyword search] --> K[Reorder]
  K --> M[Model router]
  M --> G[Model gateway] --> C[Source id check]
  M --> O[Offline stand-in] --> C
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Web app | TypeScript, React, React Router, Vite, Tailwind CSS |
| Service | Python, FastAPI, Pydantic |
| Search | Hash embeddings and BM25, held in memory by default |
| AI | A chat completions gateway, with an offline extractive stand-in |
| Tests | pytest |

## Run it

Needs Bash, Python 3.11 or later and Node.js 20 or later with npm.

```bash
cd projects/persona-twin
./run.sh setup
./run.sh demo
./run.sh test
./run.sh frontend-build
PERSONA_TWIN_STATIC_DIR=$PWD/frontend/build/client ./run.sh serve
```

Then open http://127.0.0.1:8000. With no settings the server answers with the offline stand-in, though the page loads an app list from a public file server. For a model, set `LLM_GATEWAY_URL` to the base address of a gateway that serves `/v1/chat/completions`. That call carries no key and no model name.

## Technical details

- **Privacy:** the demo is shared. A twin you create is visible to other visitors, so use invented text. With a gateway set, your question, passages and earlier chat turns can go to it.
- **Local models:** if Ollama runs on your computer with a chat model and accepts the page, **chat** can generate answers with it in your browser.
- **Data:** four personas with a few documents each, split into passages when the store starts empty. Each has a six-trait personality profile, which the offline stand-in ignores and the short gateway prompt cuts off.
- **Other backends:** other model providers, a MongoDB vector store and a Redis cache are chosen by environment variables. They need optional packages that setup does not install.
- **Limits:** chat memory is in the server's memory and is lost on restart. Gateway answers are short, and the passages sent are cut.
- **More:** [docs/DETAILS.md](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/persona-twin/docs/DETAILS.md).
