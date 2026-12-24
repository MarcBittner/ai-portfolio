# trust-amendment-eval-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://trust-amendment-eval-gate-demo.tanglement.dev

![main screen](docs/screenshot.png)

A family trust is often changed several times, and software that reads it can easily report a term that no longer applies. This demo is for the engineer who has to improve that reading without breaking what already works. It runs each new version against a set of checked answers, blocks a version that gets something newly wrong, and sends unclear wording to a person, whose correction becomes a new check. All families, people and documents are invented.

## Try it

1. Press **Reset sample data**, then **Run suite on candidate A**. It scores 10 of 11 against 7 for the shipped version, and is still **blocked**: one successor trustee that was right is now wrong. The screen shows the paragraph that caused it.
2. Press **Run suite on candidate B**. It is **safe to ship**: 10 of 11 right, 1 sent to a person, 0 newly wrong.
3. Press **Ship candidate B**. The age at the top changes from 35 to 30, and the review queue fills.
4. In the queue, under **Adeyemi Family Trust**, type `Celia Brandt` in **Value**, choose **Second Amendment (unsigned draft), §7.1** in **Supporting paragraph** and press **Save as verified case**. It is refused because that draft was never signed.
5. Type `Jonah Abara`, choose **First Amendment, §7.1** and press **Save as verified case**. The suite grows to 12 cases. Run candidate A again and it now breaks two of them.

## Why it is built this way

- A reader turns each paragraph into an operation (set, remove, revoke, restate) and plain code applies them in date order. Which document wins is a rule that can be tested, not something a model is asked to remember.
- The gate compares case by case, not by total. A version that fixes three answers and breaks one does not ship.
- When an amendment touches a section and nothing was read from it, the old value is marked as possibly out of date. A silent stale answer is the worst outcome here.
- Reviewers and models are held to the same test: the value must be in the paragraph they point to, and that document must still be in force.

## Technical details

- Go 1.22 standard library HTTP server, PostgreSQL 15 through pgx. The page is plain HTML and JavaScript built into the binary.
- `docs.go` holds the invented documents and starting cases, `read.go` the rule reader, `resolve.go` the three versions, `model.go` the model reader and its checks, `eval.go` the gate and the correction rule, `store.go` the eval cases, runs and shipped version.
- With `LLM_GATEWAY_URL` set to an OpenAI-compatible endpoint (`LLM_GATEWAY_KEY` is optional), candidates A and B ask the model to read the amendments, one call per household in parallel. A reading is dropped unless its quote is in the paragraph and supports the value. If a call fails or says nothing about a paragraph, the rule reader is used. The screen says which was used. Results with a model can differ from the steps above.
- The checks show that a paragraph contains a value, not that the model chose the right one of two names in it. The eval cases are there for that.
- Tests cover the amendment rules, the gate, review flags, correction refusals, model failure and invented model readings, and the path above over HTTP with a real database. The database test is skipped when `DATABASE_URL` is not set.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Not included: reading scanned or PDF documents, sign-in, Temporal, GraphQL.

```sh
docker build -t trust-amendment-eval-gate . && docker run -p 8080:8080 trust-amendment-eval-gate
```
