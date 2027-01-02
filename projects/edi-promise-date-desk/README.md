# Which promised claim file dates will be missed

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://edi-promise-date-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

A team leader has promised seven claim files this month. Claim files are how hospitals send their bills
to insurers. A ticket may say "ready, 6 hours" while the test file attached to it says something else.
This page reads the files, gives the date each promise can keep, and shows what a change of person does.

**Live demo: [edi-promise-date-desk-demo.tanglement.dev](https://edi-promise-date-desk-demo.tanglement.dev)**

Clients, insurers, people, claims, dates and amounts are made up.

![Seven promises with the late ones on top and the deciding line of the file open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edi-promise-date-desk/docs/screenshot.png)

## Try it

1. Press **Read the files and check the dates**. The top line says five of seven dates hold and to call Alder Creek Hospital. The open row marks the wrong claim total in one line of the file.
2. Under **Who takes this?** choose **Ben**. Alder Creek now holds and Birch Valley slips by two days.
3. Choose **Chi**, who is new to hospital claims and needs half as long again. Birch Valley holds again, and only Fir Ridge is late.
4. Open **Fir Ridge Hospital**. Its file stops half way. No choice of person changes its date.

**Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Reader | Takes the separators from the file's own first line and follows who is insured and who is the patient |
| Checks | Form of the file, required content, amounts, "if this then that", then the insurer's own rules |
| Causes | Joins findings by rule and place, so 14 bad claims are one repair |
| Dates | Each developer works one ticket at a time, six hours a working day, with a holiday and an absence |
| Open row | The deciding line, a person menu, a note to the client and a ticket for the developer |

Checks of code lists and of kinds of service (types 5 and 6) are not done.

## Why it is built this way

- **The file can move the date.** Repair hours from a written table are added to the hours on the ticket.
- **Whose fault decides what helps.** A mapping fault costs developer hours. Missing or cut-off content costs the sender's reply time, and no hour shortens it.
- **Nothing is guessed.** A cause that is not in the table gets no hours and no date.
- **The person decides.** There is no search for a best plan. The page shows what each choice does.
- **Personal values stay behind.** The server covers names, birth dates and member numbers before a file leaves. Tests show the checks find the same things.

![The Fir Ridge row, where no choice of person changes the date](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edi-promise-date-desk/docs/detail.png)

The count, from files made by `generate.py` with one planted cause or none:

| Set | Faulty files found with the right cause | Good but unusual files stopped |
|---|---|---|
| Second set, made after the rules were fixed | 56 of 56 | 0 of 24 |

15 of the 56 are well formed and show only when amounts and the insurer's rules are read. The same author
wrote the generator and the checks, and the second set differs only in its random values. It is no test on a stranger's files.

## Who runs it this way

The build network refused the pages below. What is said of them rests on search result excerpts, so open them before relying on it.

- Professional and hospital claim versions, and one reply for errors of form (999) with another for claim errors (277CA): [Medicare manual, chapter 24](https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/clm104c24.pdf).
- Numbered testing types: [a state Medicaid testing page](https://www.azahcccs.gov/Resources/EDI/EDITesting.html). Sources do not all number them alike.
- Segment count and matching control numbers: [a Medicare companion guide](https://www.cms.gov/files/document/mmsea-111-270/271-health-care-eligibility-benefit-inquiry-and-response-companion-guide-mandatory.pdf-0).
- Claim totals and claim number length: [standards body answers on balancing](https://x12.org/resources/requests-for-interpretation/rfi-2204-clm02-total-claim-charge-amt) and [on length](https://x12.org/resources/requests-for-interpretation/rfi-2091-patient-control-number).
- Required diagnosis and member number: [a state companion guide](https://www.in.gov/health/cshcs/files/837I_Companion_Guide_5010.pdf). Patient apart from the insured: [CMS answers](https://www.cms.gov/Medicare/Coding/ICD10/downloads/x12responsestotechnicalcommentsonversion5010.pdf). Diagnosis pointers: [standards body answer](https://x12.org/resources/requests-for-interpretation/rfi-1417-2400-loop-sv107-2-5010).
- Insurer rules: made up, in the ordinary shape of such a table.
- Provider number check digit: [CMS paper](https://www.cms.gov/regulations-and-guidance/administrative-simplification/nationalprovidentstand/downloads/npicheckdigit.pdf). Made-up numbers here begin with 9, which real ones do not.
- The JavaScript file is written like a code template of an integration engine such as [this open one](https://github.com/OpenIntegrationEngine/engine). No Mirth Connect runs here, and the file was not tried in one.

## Architecture

```mermaid
flowchart LR
  T[data: tickets and claim files] --> S[server.py covers personal values]
  S --> P[page.js in the browser]
  P --> C[edi_checks.js: reader and checks]
  C --> D[desk_plan.js: causes and dates]
  D --> P
```

## Stack

| Layer | Choice |
|---|---|
| Reader, checks, dates | Plain JavaScript, no imports, no build step |
| Server | Python 3.11 standard library |
| Tests | pytest, which runs the JavaScript tests under Node |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer. The tests also need Node 22; without it the JavaScript tests are skipped.

```bash
cd projects/edi-promise-date-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m edidesk.server
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no upload, nothing stored. Your choices stay in your browser tab.
- **Limits:** two claim kinds, a fixed date of January 4, 2027, and only the rules listed in the code.
- **Data:** `generate.py` makes the seven files and both count sets from fixed seeds.
- **Tests:** planted faults, dates, hostile text in a name, and no personal value in any answer.
- **Assumption:** a file with an empty required value is the sender's to fix. A wrong form or total is ours.
- **Left out:** payment files, code lists, ticket or engine connections, and an automatic planner.
- **Main choice:** checks run in the browser from the same file the tests run. Not taken: checking on the server.
- **At ten times the size:** files would be checked once on arrival and stored results planned from.
- **Real data:** claim files hold protected health information. A real desk would need access control and logging.
- **Legal duties:** in the United States, HIPAA asks for [the minimum necessary use](https://www.hhs.gov/hipaa/for-professionals/privacy/guidance/minimum-necessary-requirement/index.html) and [agreements with firms that handle the data](https://www.hhs.gov/hipaa/for-professionals/privacy/guidance/business-associates/index.html).
