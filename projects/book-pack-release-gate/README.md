# Book Pack Release Gate

A model picks decodable books for early readers. Before a new prompt goes to teachers, someone has
to know whether it is better or worse than the current one. All students, schools, books and model
answers are made up.

**Live demo: [book-pack-release-gate.demo.tanglement.ai](https://book-pack-release-gate.demo.tanglement.ai)**

## What a visitor can do
- Compare rules only, the current prompt and the new prompt, and read the release decision.
- Open a student, tick or untick taught skills, edit the model's answer and watch the checks run again.
- See what is sent to the model and what stays behind.
- Export the pick list as CSV.
- Follow a five step tour.

## How a pick is checked
The book is in the catalog, every skill it needs is taught, it is unread, in stock, in the student's
language, not picked twice, and it practises what the answer claims. A rejected or unreadable pick is
replaced by a rule pick. The reason a teacher reads is built from the catalog, not from the model's words.

## Limits
No AI model is called: answers, token counts and times are recorded examples. Nothing is saved:
a reload starts over.

## Stack
TypeScript, compiled to browser modules (the built files are committed). A small Python server serves them.

## Run
```
npm ci
npm test
npm run typecheck && npm run build
docker build -t packgate . && docker run -p 127.0.0.1:8080:8080 packgate
```
