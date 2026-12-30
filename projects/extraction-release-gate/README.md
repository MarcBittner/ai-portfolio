# Extraction Release Gate

A model reads figures out of monthly reports. Before a new prompt goes to a client, someone has to
know which figures are wrong and which of those nothing would catch. All companies, figures and
model answers are made up.

**Live demo: [extraction-release-gate.demo.tanglement.ai](https://extraction-release-gate.demo.tanglement.ai)**

## What a visitor can do
- Compare the current and the new prompt on a labelled set and read the release decision.
- See each figure with its quote and the check that holds it; edit the value, the quote or the document.
- Settle held figures and export the result as CSV.
- Follow a four step tour.

## Limits
No AI model is called: the model answers are recorded examples. The checks prove a number is in the
quoted words, not that it is the right number. Nothing is saved: a reload starts over.

## Stack
TypeScript, compiled to browser modules (the built files are committed). A small Python server serves them.

## Run
```
npm ci
npm test
npm run typecheck && npm run build
docker build -t gate . && docker run -p 127.0.0.1:8080:8080 gate
```
