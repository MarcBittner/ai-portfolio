# lab-result-turnaround-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://lab-result-turnaround-desk-demo.tanglement.dev

![the open results queue with waiting times and where the time goes](docs/screenshot.png)

A clinic orders blood work, the lab sends it back, and the patient waits to hear what it means. This desk follows each result from arrival to the message the patient gets, against a stated goal: 90% of patients told within 48 hours. It shows where the time is lost, puts the urgent results first and drafts the message for a person to send. All patients, labs, staff and results are invented.

## Try it

1. Read the four boxes at the top. They show the share told within 48 hours and how long each stage takes.
2. Press **Receive new lab files**. Two results are filed, one resend is ignored and one is held because the birth date does not match the chart.
3. Press **Open** next to Omar Haddad, then **Sign off result**, then **Draft message with AI**. The draft can take up to a minute. Press **Send to patient**: it is refused, because the potassium value is critical. Tick **I have phoned the patient about the critical value** and send again. The top boxes update.
4. Press **Open** next to **Unmatched (R-1043)**, then **File to Lena Fischer**.
5. Under **Clinic target ranges**, set Ferritin low to 20 and press **Save**, then set TSH high to 4 and press **Save**. Maya Okafor's result (L1-7001) changes to *in range*.

## Why it is built this way

- The goal is measured from timestamps, and an open result that is already late counts as a miss. Holding back a message cannot make the number look better.
- A result is filed only when record number and birth date both match. A wrong chart is worse than a delay.
- The model is sent marker names and values only, never a name, birth date or record number. Code rejects a draft that skips a flagged marker, adds a number or mentions dosing, and uses a fixed template instead. The screen says which one you are reading.
- The server, not the button, enforces clinician sign-off before anything goes to the patient, and a phone call for a critical value.

## Technical details

- Python 3.11 or later, FastAPI REST API (`/docs`), PostgreSQL through psycopg with parameterised SQL. React 18 and TypeScript, built with Vite.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest covers the flags, chart matching, the waiting-time numbers, the draft checks and the API rules against a real PostgreSQL. Vitest covers the screen's wording logic. Both run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: real sign-in (the name menu only shows the roles), real lab interfaces such as HL7, message delivery, and HIPAA compliance work.

```sh
docker build -t lab-result-turnaround-desk . && docker run -p 8080:8080 lab-result-turnaround-desk
```
