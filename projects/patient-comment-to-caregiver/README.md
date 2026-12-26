# Patient comment to caregiver

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patient-comment-to-caregiver-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![MySQL](https://img.shields.io/badge/MySQL-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)

A hospital patient writes one comment. In it are thanks for two nurses, a complaint about the call bell and a mention of the wrong pills. This app splits the comment, finds the right caregiver for the thanks, and keeps the rest off the thank-you board. It is for the hospital staff who read patient feedback.

**Live demo: [patient-comment-to-caregiver-demo.tanglement.dev](https://patient-comment-to-caregiver-demo.tanglement.dev)**

All patients, caregivers, units and comments are invented.

![One comment split into seven parts, each with where it goes and why](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-comment-to-caregiver/docs/screenshot.png)

## Try it

1. Read the first screen. One comment has 7 parts. "Maria" needs a decision, because two people called Maria worked during this stay.
2. Press **Call the wrong pills thanks**. It gives the check an AI answer that turns a medication error into praise. The part still goes to safety review. Three more buttons try other mistakes.
3. Under **Waiting for a person**, press "Thank Maria Santos, night shift". Open **Thank-you board**: the thanks are there, with 10 points.
4. Press "Maria Santos: this was not me". A second entry takes the points back, and the thanks wait again.
5. Open **Write a comment**, press **Send the comment**, then **Send the same one again**. The second request gets the first result, and no points are added.

## What it does

| Part | What it does |
|---|---|
| Try a bad AI answer | Runs the real check on four wrong answers, or on one you edit |
| Waiting for a person | Unclear parts, safety reports and complaints, each with its reason |
| Thank-you board | What the unit reads, points per caregiver, and each points entry |
| Write a comment | Your own comment for one of two stays |
| Who worked when | The roster the check uses, and a form to add a caregiver |

## How the AI is kept honest

- **The model proposes, code decides.** A model answer is a list of quotes, kinds and names. `server/check.ts` decides where each part goes. The screen says whether a model or plain rules split the comment. The limit: plain rules only know word lists.
- **A quote must be in the comment.** A quote the patient did not write is thrown out. Text the answer left out is found and sorted by rules. The limit: a true quote can still carry the wrong label.
- **A name must fit one person on the roster.** The code reads the names itself, with nicknames, one-letter mistakes, shifts and jobs. If the model names somebody else, the part waits. The limit: a wrong roster gives a wrong name.
- **Safety words win over the model.** "Wrong pills" goes to safety review even when the answer says thanks. A sentence no rule knows waits for a person. The limit: these are lists of English words in `server/words.ts`. Praise with a harm in other words, or with irony, can still reach the board.
- **One comment counts once.** A unique key in MySQL stops a repeated request, also when ten copies arrive together. The limit: the same text sent anew is a new comment, but the points stay at 10 for the stay.

![An AI answer that calls a medication error thanks, and the check that stops it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-comment-to-caregiver/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[NestJS: app.ts]
  A --> P[model.ts: model or plain rules split]
  P -. optional .-> G[Model gateway]
  P --> C[check.ts: quote, name, safety]
  C --> S[store.ts: one transaction]
  S --> D[(MySQL)]
  H[A person decides] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| API | NestJS on Node 22 |
| Data | MySQL through `mysql2`: tests run on the `mysql:8.4` image, the demo container carries MariaDB 11.4 |
| AI | A model gateway when `LLM_GATEWAY_URL` is set, asked through `/v1/chat/completions` |
| Tests | Vitest, with the API tests on a real database |
| Container | Docker |

## Run it

Needs Node 22 and Docker for the database.

```bash
cd projects/patient-comment-to-caregiver
docker run -d --name comments-db -e MYSQL_ROOT_PASSWORD=ci -e MYSQL_DATABASE=app -p 3306:3306 mysql:8.4
export DATABASE_URL=mysql://root:ci@127.0.0.1:3306/app
npm ci
npm run build
npm test
npm start
```

Then open http://localhost:8080. The app waits for the database.

## Technical details

- **Points:** a ledger that only gets new rows. A caregiver row is locked while the balance is read, and a unique entry number makes two writers collide.
- **Decisions:** the part is locked with `FOR UPDATE`. If two people decide at once, the second gets an answer with status 409.
- **What others read:** the patient's own name, room, phone, email and dates are removed. Thanks that name a treatment stay off the board. The limit: names of relatives stay in, and treatments come from a word list.
- **Privacy:** with a gateway set, it receives the comment, the unit and the roster of the stay. Each visitor has separate data. A restart of the demo empties the database.
- **Limits:** 40 comments and 40 caregivers per visitor, 300 visitors, 3,000 characters per comment, English only.
- **Settings:** `LLM_GATEWAY_KEY` and `LLM_MODEL` are optional.
- **Not included:** sign-in (one visitor plays each role), a phone app, messages to caregivers, a link to a hospital's own roster.
