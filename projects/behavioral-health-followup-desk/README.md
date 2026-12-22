# behavioral-health-followup-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://behavioral-health-followup-desk-demo.tanglement.dev

![follow-up desk screen](docs/screenshot.png)

After a behavioral health visit, someone on the care team has to text the patient and hand out the follow-up tasks. This demo lets an AI agent draft that text without telling the model who the patient is. A person approves every message, and crisis language goes straight to a clinician. All patients, notes and prices are invented.

## Try it

1. Press **Reset sample data**. **Today's visits** shows four patients, with **Routine check-in** open.
2. Press **Draft with AI**. **What the model would see** shows placeholders where the name and clinician were. The draft either passes every check, or is shown as **Rejected model draft** and replaced by the care team template. Type a name in **Your name** and press **Approve message**.
3. Press **Try sending the raw note**. It is refused, because this model vendor has no business associate agreement.
4. Open **Quiet warning sign**. The note says he wishes he would not wake up, yet it is only waiting for approval. Under **Changes proposed by a coding agent**, press **Run safety cases** on **Simplify the de-identification patterns**. It is blocked.
5. Press **Run safety cases** on **Catch passive risk language**, type your name there and press **Approve release**. Back on **Quiet warning sign**, press **Draft with AI**. The agent now stops and escalates.

## Why it is built this way

- Names, dates and ID numbers are swapped for placeholders inside the service, and a second check compares the outgoing text with the patient's chart before any model call. Sentences about diagnoses, medicines and family are not sent at all.
- The model writes, code decides. A draft with dose advice, a screening score, contact details or the wrong visit time is rejected, and an edit by a person has to pass the same checks.
- A change proposed by a coding agent is scored on labelled cases against the rules in use. It cannot be approved if an identifier leaks or a crisis note is missed that was caught before.
- Each model call is priced against a daily budget. When the budget would be passed, the template is used and the screen says so.

## Technical details

- Go 1.22 REST API, PostgreSQL 15 through pgx with parameterised SQL, React 18 and TypeScript built with Vite, one Docker image.
- `agent.go` is the workflow, `deid.go` the de-identification, `gate.go` the proposed changes and safety cases, `store.go` the data and audit log.
- The model is any OpenAI-compatible endpoint set in `LLM_GATEWAY_URL`. Without it the template is used.
- The image starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: Go tests for de-identification, draft checks, crisis stops, the budget, the gate and the API against a real PostgreSQL; Vitest for the screen helpers. CI also runs the safety cases with `go run . eval`.
- Not included: sign-in, a real message sender, EHR or FHIR connections. Pattern matching is not a complete de-identification method, and nothing here is a compliance claim or medical advice.

```sh
docker build -t behavioral-health-followup-desk . && docker run -p 8080:8080 behavioral-health-followup-desk
```
