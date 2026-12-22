# scoring-change-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://scoring-change-release-desk-demo.tanglement.dev

![release desk screen](docs/screenshot.png)

A learning platform lets a coding agent change how homework is scored. The risk is that students' grades move in ways nobody meant. This desk runs the old and new scoring on the same answers, shows whose grade moves, blocks a change that fails its checks, and releases an approved one a section at a time. The assignment, students and agent proposals are invented.

## Try it

1. Press **Reset demo**. **Partial credit on select-all questions** is selected and marked **Checks failing**.
2. Under **Answer it as a student**, tick all five boxes and press **Score both ways**. Today the answer scores 0. With the change it scores 3 of 3.
3. Press **Partial credit, revised: wrong picks subtract**. All checks pass, and the table shows how many students in each section get a different score.
4. Type what you checked under **What did you check?** (20 characters or more) and press **Approve change**.
5. Press **Release to next stage**. Only Section A now shows **New** under **Rule in use**. Press **Roll back** to undo it.

## Why it is built this way

- The checks run every possible tick pattern through the proposed rule, because the agent's "all existing tests pass" says nothing about answers no test tried.
- A failing check cannot be approved away. A passing one still needs an engineer's written note, because checks do not decide whether a grade change is fair to teachers.
- The code on screen is the code that runs: it is printed from the loaded functions, not copied into the page.
- Release is by class section, so a bad surprise reaches 30 students and can be rolled back.

## Technical details

- TypeScript throughout. Node.js HTTP server with no framework, React 18 front end built with Vite.
- Scoring rules are pure functions (`src/rules.ts`). Checks, release stages and impact are in `src/desk.ts`.
- State is in memory, resets on restart and is shared by visitors.
- Tests (`node --test`, run in CI) cover the failing draft, the approval gate, staged release, rollback and the API.
- Not included: a live coding agent (the three proposals are written in advance), sign-in, a database.

```sh
docker build -t scoring-change-release-desk . && docker run -p 8080:8080 scoring-change-release-desk
```
