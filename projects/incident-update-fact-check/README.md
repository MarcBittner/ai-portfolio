# incident-update-fact-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://incident-update-fact-check-demo.tanglement.dev

![main screen](docs/screenshot.png)

An incident commander runs several incidents at once, and every one of them owes customers an update on a clock. In a hurry it is easy to say "resolved" too early, name a cause that is only a guess, or leave a statement up after it stops being true. This demo checks each update against what is actually confirmed, refuses the ones that do not match, and asks for a correction when the facts move. The incidents, numbers and status page are invented.

## Try it

1. Press **Reset sample data**, then **Check draft**. The waiting SEV1 update gets 5 problems: it says resolved, gives a cause that is only suspected, understates the damage with a wrong number, and promises no next update.
2. Press **Rewrite from confirmed facts**. The **Update** box now holds a draft built from the record, and the line under it says whether a language model or the rules wrote it.
3. Press **Publish to status page**. The status page does not answer, and the screen says it is unknown whether the update posted.
4. Press **Retry publish**. The app asks the status page first, finds that the update had arrived, and records it once.
5. Press **Add new monitoring reading**. Errors climb back to 22%, the update you just published is marked wrong, and a correction is ready in the **Update** box.

To see other rules, open the SEV2 or SEV3 incident and press **Check draft**: possible data exposure waiting on Legal, and a sentence that belongs to a different incident.

## Why it is built this way

- The check runs again on the server at the moment of sending, so an edited or old draft cannot slip through.
- A lost reply is treated as unknown, not as failed. Retry looks for the post first, and if it never arrived, the text is checked again against current facts before it is resent.
- What was already published is re-read every time a fact changes, because a true statement can turn false later.
- A language model may write the draft, but plain code decides whether it is shown. If it fails the check or does not answer, the rule-based draft is used and the screen says so.

## Technical details

- Python 3.11, FastAPI, plain HTML and JavaScript. State is held in memory, shared by all visitors, and reset on restart or with the button.
- `rules.py` holds the check and the rule-based draft, `store.py` the publishing and recovery, `ai.py` the model call. The status page is a stand-in inside the app whose first reply is lost after each reset.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the rule-based draft is used.
- Tests cover each rule, the rule-based drafts, the refusal at publish time, both kinds of lost send, corrections, Legal sign-off and the model fallback.
- The check matches patterns. It catches the claims listed above, not every false sentence, so a person still reads before sending.
- Not included: sign-in, a real status page or email connection, paging people, incident reviews and follow-up actions.

```sh
docker build -t incident-update-fact-check . && docker run -p 8080:8080 incident-update-fact-check
```
