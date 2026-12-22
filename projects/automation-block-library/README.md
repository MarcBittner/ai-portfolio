# automation-block-library

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://automation-block-library-demo.tanglement.dev

![workflow builder, request trace and health panel](docs/screenshot.png)

Sales, Marketing and Finance want to automate their routine questions, and one engineer cannot build every workflow by hand. Here each team assembles its own from shared blocks, such as "Find the policy" and "Hold for a person", and it goes live only after the team's test cases pass. All policies and requests are invented.

## Try it

1. Stay on **Sales** and press **Run tests**. 3 of 4 checks pass: the workflow would answer a 30 percent discount on its own.
2. Press **Publish**. It is refused.
3. Press **+ Check the limit** and **+ Hold for a person**. Press **↑** on **Check the limit**, then **↑** on **Hold for a person**, so both sit above **Draft the reply**. Press **Publish**. Version 1 is live.
4. Press **Send request**. The 25 percent discount in the box is held for approval and no reply is written.
5. Tick **Simulate a policy search outage** and press **Send request** again. The request fails to the manual queue and an alert shows availability below 99.9%.

**Reset sample data** starts over.

## Why it is built this way

- The test cases are written before any workflow exists, so a team cannot publish by writing tests that suit what it built.
- The server runs the tests again on **Publish**. Editing a draft never changes the live version.
- Limits and approvals are plain code. A model only words the reply, and a draft with a number that is not in the policy or the request is replaced by the policy text.
- A failed search is counted and sent to a person, never answered from guesswork.

## Technical details

- Python 3.11 and FastAPI, a JSON API (`/docs`) and one HTML page with plain JavaScript.
- Policy search is keyword overlap within one department. It is not embeddings or a vector database.
- Replies are worded by a model through an OpenAI-compatible endpoint set in `LLM_GATEWAY_URL`. Without it the policy text is quoted.
- Each request logs team, version, outcome and time taken. The health figures cover requests since the last restart or reset.
- `infra/main.tf` is Terraform that builds and runs the container on a Docker host with a health check.
- State is in memory and visitors share it.
- Tests (pytest) cover the publish gate, block order, versioning, the outage alert and the rejected draft, and run in CI.
- Not included: sign-in, real connections to CRM, marketing or finance systems, saved history, an approval inbox.

```sh
docker build -t automation-block-library . && docker run -p 8080:8080 automation-block-library
```
