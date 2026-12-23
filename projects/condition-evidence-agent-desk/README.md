# condition-evidence-agent-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://condition-evidence-agent-desk.demo.tanglement.ai

![the agent's suggestion with the chart lines behind it](docs/screenshot.png)

A doctor has a few minutes before each visit, and a long chart can hide a chronic condition that nobody added to the problem list. This agent reads the chart first, suggests what is missing, shows the lines that support each suggestion, and waits for the doctor to accept or reject it. All patients and records are invented, and nothing here is medical advice.

## Try it

1. Press **Find missing conditions**. For Alma Reyes you see one suggestion, *Chronic kidney disease, stage 3*, with two low lab results and a note line. Her sister's diabetes is under **Looked at and not suggested**.
2. Press **Accept**. A kidney follow-up appears under **Follow-up tasks** and the condition joins her problem list.
3. Click **Bruno Haas**, press **Find missing conditions**, type `Recovered since discharge` in **Reason for rejecting**, then press **Reject**.
4. Press **Run the release check**. It now says *Blocked*, with 1 wrong: your rejection became a labelled test case, and the agent still suggests it.
5. Click **Dov Lerner** and press **Run a careless agent**. Under **Tool calls** you see it refused when it asks for another practice's patient, writes to the chart, cites a line it never read, or treats a relative's illness as his. It stops at 30 calls.

## Why it is built this way

- **The planner only asks; code decides.** Whether the next call is chosen by fixed rules or a model, it passes the same checks: allowed tool, allowed role, this patient only, cited lines actually retrieved, and the evidence rule for that condition.
- **Patient and practice come from the signed-in session, never from a tool argument.** A confused or manipulated model has no way to name another patient.
- **Nothing reaches the problem list without a doctor.** The agent has no tool that writes to the chart.
- **Fixed rules are the default.** For lab thresholds and stated diagnoses, plain code is cheaper and repeatable. **Let a live model choose the calls** asks a hosted model, when one is configured, under the same checks, and falls back to the rules when it is slow or replies badly.

## Technical details

Python 3.11 and FastAPI, with a React and TypeScript screen.

- **Ingestion** (`index.py`): progress notes, a lab feed and medication lists are parsed, lab names are normalized, duplicate rows are dropped, and each line is stored with its practice, patient, date and source.
- **Retrieval:** SQLite full-text search ranked by BM25, filtered by practice and patient. There are no embeddings.
- **Agent** (`agent.py`): a tool loop with a 30 call limit and a 4000 character context budget. Names, record numbers, birth dates and phone numbers are removed before a planner sees any line.
- **Review and audit** (`api.py`): physician-only decisions, an audit log, and state kept separately for each visitor in memory.
- **Tests:** ingestion, redaction, practice isolation, refused calls, roles, model reply handling, review rules and the labelled patient cases.
- **Not included:** real sign-in (the **Signed in as** menu stands in for it), a real health record connection, durable storage, and clinical validation. Redaction covers the known identifiers of the current patient, not free-form text about other people.

```
docker build -t conddesk . && docker run --rm -p 8080:8080 conddesk
```
