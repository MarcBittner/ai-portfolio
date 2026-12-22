# pr-review-mentoring-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pr-review-mentoring-desk-demo.tanglement.dev

![review findings with mentoring comment boxes](docs/screenshot.png)

A junior engineer opens a code change with real problems, and a senior engineer has to catch them, explain why they matter and record what was decided. This tool finds the risky lines, will not let the change be approved until each serious finding has an explanation, and keeps a short design record. The sample code and people are invented.

## Try it

1. Press **Load: Add session reminder endpoint**, then **Run review**. You see 8 findings, 7 of which need an answer.
2. Press **Approve** straight away. It is refused because findings are still unanswered.
3. Write a comment on each blocker and major finding and press **Add comment**. A comment under 10 characters is rejected with a message naming the problem.
4. Press **Approve** again. It succeeds and a design record form appears. Edit it and press **Save and accept**.
5. Press **Load: Validate and test the reminder window**, then **Run review**, to see a clean change with no findings.

## Why it is built this way

- The approval rule makes the reviewer explain, which is the mentoring, not just a list of errors.
- The checks are fixed pattern rules on added lines only, so results are repeatable and each points to a file and line. They help a human reviewer and do not replace one.
- Errors name the field that failed, and a business rule refusal is a 409, so a caller can act on it.

## Technical details

- React front end, Node 20 with Express 4, in-memory store, multi-stage container.
- `server/analyzer.js` parses the diff and holds the rules: SQL built by joining strings, a secret in source, personal data in logs, unchecked request body, promise without a catch, leftover console output, no test in the change.
- REST API with an OpenAPI summary at `/api/openapi.json` and a pull request webhook at `/api/webhooks/pull-request`.
- `npm test` covers diff parsing, the rules, the approval gate, error handling, the webhook and the design record.
- Not included: a database (a restart empties it), sign-in, a live connection to a code host, any language model.

```sh
docker build -t pr-review-mentoring-desk . && docker run -p 8080:8080 pr-review-mentoring-desk
```
