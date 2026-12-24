# Machine-translation post-edit term desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mt-post-edit-term-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For linguists who post-edit machine-translated AI and security texts against a glossary. The costly part is a term question that is answered late: a search finds the old word in the wrong lines too. This desk checks each glossary term by its meaning, lets work go on while a question is open, and brings back only the confirmed lines the answer changes.

**Live demo: [mt-post-edit-term-desk-demo.tanglement.dev](https://mt-post-edit-term-desk-demo.tanglement.dev)**

The texts, the glossary and the answers are invented.

![A batch of source and machine lines, with a number a million times too large in line 2](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mt-post-edit-term-desk/docs/screenshot.png)

## Try it

1. In line 2 the German number is 1,000,000 times too large: a trillion is a "Billion" there. Press **Suggest an edit**, then **Use edit and confirm**.
2. Press **Confirm all clean lines**. Ten more lines close. Some are provisional, because "safety" and "security" share one German word.
3. In the question on the right, press **Send question**. You now play the project team: leave the first answer selected and press **Receive this answer**. **Undo** takes it back.
4. Lines 3, 6 and 8 come back. The card also says that a plain search finds nine lines, and that four of them must stay as they are.
5. Open line 14, "Wrong meaning", and press **Suggest an edit**. The word, its compound and the pronoun before it change together. Try the same path in **Japanese** or **Korean**.

## What it does

| Part | What it does |
|---|---|
| Today's batch | Source and target line by line, with findings on terms, numbers, names and style |
| Questions for the project team | Finds two source terms with one approved word, drafts the question, and applies the answer |
| Use your own text | Takes pasted pairs or an XLIFF 1.2 file, and your glossary |
| Download XLIFF | Writes the edited file, with open lines marked as needing review |

## How the AI is kept honest

- **A model may suggest a line, and code decides if you see it.** The same rules that check your edits check the model's. If one fails, the edit is thrown away and the rule-made edit is shown with the reason. The rules check terms, numbers, names and style. They do not judge whether the sentence reads well.
- **Without a model the desk still works.** Rules swap the word and adjust German, Spanish, French and Italian articles and Korean particles. They do not change adjectives or verbs, and the screen says so.
- **The rules do not guess a meaning.** "Training" can be for a model or for staff, and each has its own word. Clue words in the line decide. When the lead is too small, as in line 15, a person picks or asks.
- **An answer reopens a line only when its check fails.** A line where the old word stands for the other term stays closed. This depends on the glossary: a term that is not in it is not checked.
- **A line you keep against a rule needs a reason.** The reason goes into the file as a note, and it lapses when the wording changes.

![After the answer: three confirmed lines came back, four search hits stay untouched](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mt-post-edit-term-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[Lines and glossary] --> C[Checks in the browser]
  C --> D[Line by line desk]
  D -->|term answer| R[Ripple: which lines fail now]
  R --> D
  D -->|Suggest an edit| F[FastAPI]
  F -->|if set| M[LLM_GATEWAY_URL]
  F -->|edit or refusal| C
  D --> X[XLIFF file]
```

## Stack

| Layer | Choice |
|---|---|
| Checks and screen | TypeScript, React 19, Vite |
| Server | Python 3.11, FastAPI, httpx |
| Model | A chat completions address, optional |
| Tests | Vitest and pytest |

## Run it

Needs Docker, or Node 22 and Python 3.11.

```bash
docker build -t mt-post-edit-term-desk .
docker run -p 8080:8080 mt-post-edit-term-desk
```

Tests:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** your lines stay in the browser's local storage. With a model connected, a line goes to it when you press **Suggest an edit**. The server stores no text.
- **Model settings:** `LLM_GATEWAY_URL`, and if needed `LLM_MODEL` and `LLM_API_KEY`. `LLM_DAY_CAP` limits the calls per day. A failed call answers 424.
- **Numbers** are compared by value, so 1.5 trillion equals 1.5兆 and 4.5 million equals 4,5 Mio. A version such as TLS 1.3 is copied as it is. The word "version" or a capitalised word before it gives it away.
- **Word matching** knows common endings and German compounds, not full grammar. It can accept a wrong ending.
- **Limits:** 500 lines and 1,000 glossary rows. XLIFF 2.0 is refused, and so is a file for another region, such as es-MX.
- **Minutes** in the report are words divided by your words per day, for an 8-hour day.
- **Not included:** sign-in, shared batches, translation memory, a real link to a project team. In the demo you give their answer yourself.
- **Tests:** the expected findings and edits for the six languages were written by hand before the code. No native reviewer has read the sample lines.
