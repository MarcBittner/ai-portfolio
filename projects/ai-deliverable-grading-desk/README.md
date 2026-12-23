# ai-deliverable-grading-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-deliverable-grading-desk-demo.tanglement.dev

![grading desk with a spreadsheet answer and four automatic checks](docs/screenshot.png)

An AI assistant can hand back a spreadsheet, memo or slide deck that looks finished and is wrong. The people who train it need to know exactly what is wrong, where, and how bad. This desk checks the answer against the source data, lets a reviewer add judgement, and saves one structured feedback record per review. All data and answers are invented; no model is called.

## Try it

1. Open **Regional sales summary** and press **Confirm** on each of the four **Automatic checks**.
2. Click cell **B6** in **The AI answer**. In **Suggested fix** type `=SUM(B2:B5)` and press **Test formula**. It reads *Fix works: gives 570*.
3. In **Comment** write *The Q1 total leaves out West* and press **Add note**.
4. Set **Accuracy score** 2, **Quality score** 4 and **Usability score** 3, type a reason beside each, choose **Verdict** *needs edits* and press **Submit review**.
5. The record appears under **Feedback records**. Press **Download JSONL** to get it as a file.

## Why it is built this way

- Code checks what code can check: formulas, figures, missing sections and length limits. The reviewer judges tone, advice and clarity.
- A check is only a claim. The reviewer confirms it or says why it is not a problem, so a wrong check does not reach the training data unnoticed.
- The server refuses a record that contradicts itself, such as a high score or *use as is* on an answer with a major issue.
- A suggested formula is calculated against the source before it is trusted.

## Technical details

- TypeScript throughout: React 18 front end built with Vite, Node 22 server on the built-in `http` module with no runtime packages.
- The server and the browser share the types, the checks and a small formula evaluator (arithmetic, `SUM`, `AVERAGE`) that never runs code from input.
- Routes: `GET /api/tasks`, `GET /api/tasks/:id/sheet.csv`, `POST /api/try-fix`, `GET|POST /api/records`, `GET /api/records.jsonl`, `POST /api/reset`, `GET /health`.
- Tests: Vitest for the formulas, the checks and the API over real HTTP.
- Records are held in memory, shared by all visitors and cleared on restart.
- Not included: sign-in, a database, uploading your own files, reading .xlsx, .docx or .pptx.

```sh
docker build -t ai-deliverable-grading-desk . && docker run -p 8080:8080 ai-deliverable-grading-desk
```
