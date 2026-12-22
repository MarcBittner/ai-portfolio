# coursework-analysis-ta-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

A desk for a teaching assistant on applied AI college courses: AI Integration in Business I and II, and Applied AI for Document and Linguistic Analysis. Students use AI tools on business documents; the TA has to grade fairly, say something useful quickly, and teach them to check what the tool produced.

**Live:** https://coursework-analysis-ta-desk-demo.tanglement.dev (all students and documents are invented; it may take a moment to wake).

## Try this (about 3 minutes)

1. Pick **Student F**. The flags show figures that are not in the source document and customer contact details copied into the report.
2. Read the rubric: every point is tied to a sentence the student wrote.
3. Add the word "obviously" or an invented quote to the feedback and press **Check my feedback**.
4. See the class table, the discussion exercises built from the most-missed skills, and the outreach messages for students who are behind.
5. Paste any text under **Office hours** for reading ease, tone words, hedges, absolute claims, passive voice and personal data.

## What it does

- **Linguistic and document analysis** in plain code, so a student can be shown how each number was found.
- **Rubric evidence**: the criterion, the matched sentence and suggested points. The TA decides the grade.
- **Checked feedback**: quotes must exist in the work, no personal data, no invented figures, a next step.
- **Responsible AI**: unsupported figures and personal data are surfaced before anything else.

## Technical details

Python, FastAPI, one static page, no database, nothing stored. The rubric matches wording, not meaning, and the page says so. A live model is optional and only rewords the code-written feedback; its text is used only if it passes the same check.

```
pip install -e '.[dev]' && pytest && PYTHONPATH=src uvicorn tadesk.api:app --port 8080
```
