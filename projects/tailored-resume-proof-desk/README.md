# Tailored Resume Proof Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tailored-resume-proof-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Hono](https://img.shields.io/badge/Hono-5-E36002?logo=hono&logoColor=white)](https://hono.dev/)
[![Postgres](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A resume rewritten for each job can end up claiming things the person never did, and the job
seeker answers for it in the interview. This app checks each tailored line against the resume
it came from and marks the words that have no source. When a fact in the resume is corrected, it
shows what that does to each copy already made.

**Live demo: [tailored-resume-proof-desk-demo.tanglement.dev](https://tailored-resume-proof-desk-demo.tanglement.dev)**

The resume, employers and postings are invented.

![A tailored resume with two lines held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tailored-resume-proof-desk/docs/screenshot.png)

## Try it

1. The first screen shows a resume for **Online grocer**. **Score as written** is 100, **Score you can back up** is 82. Press **Mark as sent**. It is refused: 2 lines say more than the resume does.
2. On each red line press **Suggest wording**, then **Use this wording**. Both scores are now 82, because the resume has no Airflow. Press **Mark as sent** again and it goes through.
3. Open **My resume**. On the "Cut late deliveries by 40%" line press **Correct this line** and change 40% to 14%. A table under it shows what happens to the four applications before you save.
4. Press **Save correction**, then **Hospital group**. The person wrote that line, so the app asks first. Press **Use the corrected line**.
5. Under **Applications**, open **City transit agency**. It was sent with 40%, so it stays as it went out, and you get a note to the employer.

## Screens

| Screen | What it does |
|---|---|
| Applications | Each tailored copy with its score, the held words underlined, and the reason beside them |
| Add a job posting | Reads the skills from a pasted posting and makes a new copy in its spelling |
| My resume | The one place where facts are corrected, with a preview of the effects |
| Check your own | Compares a pasted resume with a pasted tailored version. The text stays in the browser |

## How the AI is kept honest

- **The model gets no special trust.** Its wording passes the same check as typed text, with the same blind spots. A refused try is shown with the reasons and the model gets one more.
- **The check reads claims, not style.** It compares numbers, tools, names and level of responsibility. "Helped" may not become "led", 40% may not become "over 40%", and a tool from one job may not move to another. A statement of two words or more that shares none with its job is held too.
- **Unproven skills earn no score you can back up.** A skill the check holds counts only in **Score as written**. Skills outside the app's own list do not count in either score.
- **It works without a model.** Then the suggestion is the resume line in the posting's spelling, with no new phrasing, and the screen says that rules wrote it.
- **The database keeps a sent resume as it went out.** A PostgreSQL trigger refuses changes to its lines, also from direct SQL. Deleting the whole workspace still removes it.

![A correction and its effect on each application](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tailored-resume-proof-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screens] -->|JSON| H[Hono API]
  C[Claim check, carry and score] --- B
  C --- H
  H -->|Drizzle| D[(PostgreSQL)]
  H -->|optional| M[OpenAI-compatible model]
  M -->|wording| C
```

The browser and the server run the same check. The server decides.

## Stack

| Layer | Choice |
|---|---|
| Screens | TypeScript, React 19, Vite |
| API | Node 22, Hono, Zod |
| Data | PostgreSQL 17, Drizzle ORM, SQL migrations |
| Tests | Vitest, against a real PostgreSQL |

## Run it

Needs Docker. For the tests, also Node 22.18 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/tailored-resume-proof-desk
docker build -t proof-desk .
docker run -d -p 8080:8080 proof-desk        # http://localhost:8080
docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:17
npm ci
DATABASE_URL=postgres://postgres:postgres@localhost:5432/postgres npm test
```

Set `LLM_GATEWAY_URL` to use a model. `LLM_MODEL` and `LLM_API_KEY` are optional.

## Technical details

- **Two at once:** every write locks the visitor's workspace row, so a correction and a send cannot cross. A stale tab gets a 409 with the current text.
- **Evidence:** a tailored line has a foreign key to the exact revision of the resume line it rests on.
- **Privacy:** each browser has its own workspace under a random id. Workspaces idle for six hours are deleted when a new visitor arrives. A restart clears all. "Check your own" sends nothing to the server.
- **Speed:** the build fails if scripts and styles pass 90 KB compressed.
- **Score:** it finds the posting's skills by literal spelling, from a fixed list in `src/core/skills.ts`. A need counts three times a nice-to-have. Real applicant tracking systems differ.
- **Limits of the check:** it reads English and works by rules. An invented word inside a true sentence can slip through, such as "with a team". So can an unknown tool in lower case or as the first word of a line. A true rewording can be held; correcting the resume line releases it.
- **Model limits:** 30 calls per visitor per hour and 400 a day, then rules take over.
- **Not included:** sign-in, file upload, PDF or Word export, real sending, billing and a jobs feed.
