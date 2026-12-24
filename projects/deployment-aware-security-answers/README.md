# deployment-aware-security-answers

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://deployment-aware-security-answers-demo.tanglement.dev

![main screen](docs/screenshot.png)

An architect at a software vendor answers security questionnaires for several large customers at once. The standard answers were written for the version the vendor runs itself. In the customer's own cloud or data center, some of them are wrong. This demo finds the wrong ones before they go out, and finds the sent ones that become wrong when the customer changes the deployment. The vendor, the customers and all answers are invented.

## Try it

1. Press **Reset sample data**, then pick **Harrow Valley Health**. The first line reads **7 of 12 standard answers are untrue for Harrow Valley Health**. Each one shows the draft crossed out and what is true for **Customer cloud**.
2. Press **Fix all 8**. Five drafts get an approved answer that fits. Three have none, so they go to the teams that own them. Under **Waiting on other teams**, *Backup and recovery* is late. **Put first** is refused, because it would make Dunmore Rail late. **Escalate** brings it to Wed 3 Mar.
3. Press **Send 9 answers**. The reply under **What Harrow Valley Health has received** takes back a sales promise from 12 Feb and gives a date for the three open answers.
4. Press **Add the new rule**: nothing may leave their network. Customer cloud now fails. Press **Move to On-premises**. The first line reads **3 of the 9 answers you sent Harrow Valley Health are no longer true**.
5. Press **Send corrections**. Two answers are replaced. The third is withdrawn, because no approved answer exists yet, and Infrastructure gets the request.

## Why it is built this way

- Each answer lists the facts it claims, such as who holds the encryption keys. Code compares them with one table of facts per deployment. So the same check works for a new draft, a sent answer and a sales promise.
- The app never makes up an answer. It uses one that is already approved, or asks the team that owns it. A finished answer joins the library and serves the next customer with the same question.
- An untrue answer that was sent is withdrawn at once, even when the new one is not ready. The customer should not keep relying on it.
- A language model may write the cover note only. Code checks the deployment name, the dates, the counts and a list of banned claims. If the note fails, or there is no model, a standard text is used and the screen says so.

## Technical details

- Python 3.11 and FastAPI (`/docs`), React 18 and TypeScript, built with Vite. One Docker image.
- `rules.py` holds the decisions, `desk.py` the state and the actions, `data.py` the invented facts, answers and customers, `ai.py` the cover note and its check.
- State is in memory. Visitors share it, and a restart brings the sample back. The calendar starts on Monday 1 March 2027 and moves with **Next working day**.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible address. Without it the standard text is used.
- Tests cover untrue and expired answers, refused sending, team queues and escalation, a change of deployment, corrections and withdrawals, reuse of finished answers, and the check of the cover note.
- Not included: sign-in, import of questionnaire files, real sending, public holidays. The claims of each answer are entered by hand, not read from its text. The check of the cover note does not judge the meaning of every sentence.

```sh
docker build -t deployment-aware-security-answers . && docker run -p 8080:8080 deployment-aware-security-answers
```
