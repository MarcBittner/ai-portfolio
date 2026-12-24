# Background screening desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://background-screening-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![JavaScript](https://img.shields.io/badge/JavaScript-no_framework-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)

When an employer checks a job applicant's background, a slow or careless step can cost a
person a job. This app walks one order from the candidate's signature, through the court
records that come back, to the notices an employer must send before turning someone down.

**Live demo: [background-screening-desk-demo.tanglement.dev](https://background-screening-desk-demo.tanglement.dev)**

All people, courts and cases are invented, and the searches are simulated.

![Queue of screening orders with their stage and next step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/background-screening-desk/docs/screenshot.png)

## Try it

1. Press **Reset demo data**. Open **Jordan Reyes**, then **Open the candidate's screen**. Press **I have read this**, tick the box, type `Jordan Reyes` and press **Sign and start**. The searches run only now.
2. Go to **All orders** and open **Sam Okafor**. Three court records came back: one is reported, one belongs to a person with another birth date, and one **Needs a person**.
3. On that last record, type a reason such as `Name match only` and press **Leave out**.
4. Press **Draft the pre-adverse notice**, read it, then **Send pre-adverse notice**. Press **Send final notice** and the app refuses, naming the date the waiting period runs to.
5. Press **Candidate disputes**, then **Demo: skip the waiting period**, then **Send final notice**. It is still refused. **Close dispute after reinvestigation**, send again, and read the **Audit trail**.

## Screens

| Screen | What it does |
|---|---|
| Screening orders | Who is waiting, on what, the next step, and the SQL behind the table |
| Candidate's screen | The disclosure on its own page, then the authorization and typed signature, sized for a phone |
| Order | Returned records with the reason for each verdict, the notices, disputes and the audit trail |

## How the AI is kept honest

A language model only rewrites the pre-adverse notice in plainer words. The verdicts come from rules.

- **A draft has to keep the case numbers.** It is compared with the reportable records, and a draft that drops a case number, the word dispute or the name of the rights law is thrown out for the standard template.
- **A number that is not in the records rejects the draft.** This catches an invented date or deadline. It does not catch an invented statement written without digits, so a person reads the draft before sending.
- **The reviewer can edit, and the same check runs on what is sent.** It applies to the text in the box when **Send pre-adverse notice** is pressed.
- **The source of the text is shown.** The line above the draft says whether a model wrote it, including the small fallback model, or the template did. With no model reachable, the template is used.

![An order with a reported record, a different person's record and one waiting for a decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/background-screening-desk/docs/review.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: HTML, CSS, JavaScript] -->|JSON| G[Go net/http]
  G --> R[Reporting rules]
  G -->|pgx| P[(PostgreSQL)]
  G -->|optional draft| M[Language model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard `net/http` router |
| Data | PostgreSQL 15 through pgx |
| Front end | Plain HTML, CSS and JavaScript, no build step |
| Model | An OpenAI-style chat endpoint set by `LLM_GATEWAY_URL`, template fallback |
| Tests | Go tests for the rules, and for the order flow and HTTP routes against a real PostgreSQL |

## Run it

Needs Docker.

```bash
docker build -t background-screening-desk .
docker run -p 8080:8080 background-screening-desk
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to an empty value to use the template only.

## Technical details

- **State changes:** each action locks the order row, checks the rule, changes the data and writes the audit line in one transaction.
- **Queue query:** one statement with a lateral join collects each order's searches and record count. A partial index covers open orders.
- **Reporting rules:** a birth date mismatch or an expunged case is left out. A non-conviction older than seven years is left out. For a candidate in California, so is a conviction older than seven years. A missing birth date, a different name, a pending case or a recent dismissal goes to a person.
- **Waiting period:** five business days, a common practice and not a number set by statute. Public holidays are not counted.
- **Data:** visitors share one data set. **Reset demo data** and each restart put it back.
- **Privacy:** the only thing a visitor types is a signature and a reason. Do not type real personal data.
- **Limits:** this is not legal advice and the rules are a small part of the law. There is no sign-in, real search provider, email, state-specific form or summary of rights document.
