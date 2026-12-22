# Prescription history check desk

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg?branch=main)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

**Live:** https://rx-history-check-demo.tanglement.dev

![The queue of waiting prescriptions beside one patient's findings and fill history](docs/screenshot.png)

Before a pharmacist dispenses an opioid or another controlled substance, someone has to look at what the patient already
has, including fills from pharmacies outside the health system. This demo does that first pass. It puts the riskiest
prescriptions at the top, shows which records caused each warning, drafts a chart note and refuses any sentence the
records do not back up. All patients, prescribers, pharmacies and records are invented.

## Try it

1. Press **Reset demo data**. **Harold Vance** is first in the queue, marked **High risk**, with five findings.
2. Press **Draft with a planted error**. Six sentences are marked **Supported**. One, about fentanyl, is marked
   **Refused** with the reason.
3. Press **Release to dispense** with the reason box empty. You will see "Write a reason of at least 15 characters".
4. In **Reason**, type `Call Dr. Amari about the alprazolam overlap`, then press **Hold and call prescriber**.
5. Read the **Audit log**. It has your decision and the saved note. The fentanyl sentence is not in it.

## Why it is built this way

- **Fixed rules decide the risk, not a model.** Dose, overlap, early refill and multiple prescriber checks give the same
  answer every time, and each one has tests.
- **The model only writes, and its writing is checked.** A sentence must cite a record, and every drug name, number and
  date in it must appear in the records it cites. The server checks again when the note is saved.
- **The drafter never sees who the patient is.** It is given record numbers and clinical fields, with no name, birth date
  or patient number. The screen shows exactly what it was given.
- **The audit log cannot be edited.** A database trigger rejects changes and deletions, so the rule holds even if the
  application code is wrong. Reset demo data rebuilds the whole demo database, log included.

## Technical details

**Stack:** Python 3.11, FastAPI, PostgreSQL, React 18, TypeScript, Vite.

**How it is put together:** `src/rxdesk/rules.py` holds the checks, `note.py` the drafter and the sentence check,
`api.py` the REST endpoints, `schema.sql` the tables and the trigger. `web/` is the screen. One container serves both
and carries its own PostgreSQL. Set `DATABASE_URL` to use another server.

**Drafting:** with `ANTHROPIC_API_KEY` set, the server asks a Claude model for the note. Without it, as on the live demo,
a built-in drafter writes the note from the findings, and the screen says so. The sentence check is the same for both.

**Morphine milligram equivalents** use the factors in the CDC Clinical Practice Guideline for Prescribing Opioids (2022).

**Tests:** each rule, the refusal of unsupported sentences, that no identity reaches the drafter, the model reply parser
(with a stand-in for the model), the decision rules, the audit trigger and the screen's helpers. The code was written
with Claude Code, and these tests are how its output is checked. API tests need `DATABASE_URL`.

**Not included:** sign-in and user roles, HL7 or FHIR interfaces, a connection to a real monitoring program, and drugs
outside the demo data. The sentence check does not judge meaning, so a pharmacist still reads the note. This is not a
clinical tool.

**Run it:** `docker build -t rxdesk . && docker run --rm -p 8080:8080 rxdesk`, then open http://localhost:8080
