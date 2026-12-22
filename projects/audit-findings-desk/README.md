# audit-findings-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://audit-findings-desk-demo.tanglement.dev

![findings desk with a drafted finding](docs/screenshot.png)

A smart contract audit team writes its findings by hand, and the client gets them as a document. This desk turns a researcher's rough notes into a structured finding, has a second person review it, shows the client only what was published to them, and keeps the finding open until a retest passes. The clients, contracts and findings are invented.

## Try it

1. Keep **Signed in as** on *Researcher*. Press **Load sample notes**, then **Draft finding**. Four steps appear: a test private key was removed, similar past findings were found, a draft was written, and it was checked against the notes.
2. Press **Save as draft**, then **Send to review**. There is no publish button: the author cannot publish their own finding.
3. Change **Signed in as** to *Lead reviewer*. Open the `withdraw()` finding that is *in review* and press **Publish to client**.
4. Change to *Client: Tidewater Vaults*. You see only published findings, with no internal notes. Open the `withdraw()` finding, type `9f3c2a1` in **Fix commit** and press **Submit fix**.
5. Change back to *Researcher*, open the same finding and press **Retest passed**. It reads *resolved* and lists who did each step.

**Reset sample data** puts everything back.

## Why it is built this way

- Secrets are removed before the notes are searched, sent to a model or saved. Audit notes often hold keys, and a report must not.
- Only the same client's past findings go to the model. Other clients' findings are shown to the researcher for reference, so one client's details cannot be written into another's report.
- The model's reply must match a schema and name a contract and function that are in the notes. If it does not, or no model answers, fixed rules write the draft and the screen says so. Severity is computed in code from impact and likelihood.
- The server enforces every role and step. A client request for another client's finding, or for an unpublished one, returns "not found".

## Technical details

- TypeScript throughout: Node.js 22 with Fastify and zod, React 18 built with Vite.
- PostgreSQL 15 with parameterised SQL, full-text search for retrieval, and numbered SQL migrations in `migrations/`, each applied once.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests (Vitest): severity and review rules, secret removal, model output checks, and the API against a real PostgreSQL.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the rules write the draft.
- Not included: sign-in. The **Signed in as** list stands in for it, so anyone can pick any role. File attachments and report export are also left out.

```sh
docker build -t audit-findings-desk . && docker run -p 8080:8080 audit-findings-desk
```
