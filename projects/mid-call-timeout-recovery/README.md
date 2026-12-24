# mid-call-timeout-recovery

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://mid-call-timeout-recovery-demo.tanglement.dev

![main screen](docs/screenshot.png)

A phone agent is halfway through a return when the order system stops answering. The caller is waiting, and nobody knows whether the money moved. This demo replays that call, shows what the caller heard next to what the order system really holds, and tests three rules for what the agent should do. The order, the calls and the order system are invented.

## Try it

1. Open the page. It shows **Retry on timeout** with **Write succeeds, reply is lost**. The banner reads "The caller heard one refund. The order system paid two."
2. Press **Same key, read back, else hand off**. The banner reads "Every write happened once, and everything the agent said is true." The call shows the agent saying it is checking before it goes on.
3. Press **Write succeeds, then system goes down**. The agent says it cannot confirm the refund, and a **Waiting for a person** box appears.
4. Press **Try to reconcile now**. It answers 424 and the call stays in the queue. Then press **Order system is back: reconcile**. The refund is found and not sent again, and the confirmation text goes out.
5. Press **Run release check**. Only the third rule reads **Can ship**.

## Why it is built this way

- A timeout has three possible answers: it happened, it did not, or nobody knows yet. The agent may only say "done" or "failed" when it knows. Otherwise it says it cannot confirm and hands the call to a person.
- Reading back before a retry is not enough, because a slow write can land after the read. Each write carries a key made from the order and the action, so the order system can refuse a second copy, even on a later call.
- The verdict comes from comparing the order system's records with what the agent told the caller. It does not trust the agent's own account.
- A model may word the refund line, but code checks it before it is spoken. An unconfirmed refund cannot be called done, and no amount or time frame can be made up.

## Technical details

- Python 3.11, FastAPI, plain HTML and JavaScript. Calls are held in memory.
- `engine.py` holds the simulated order system, the three rules, reconcile and the release check. `speech.py` words and checks the refund line. `api.py` serves both and the page.
- Time on the call is simulated: a normal tool call takes 0.4 s and a timeout takes 2 s.
- With `LLM_GATEWAY_URL` set, the refund line comes from an OpenAI-compatible endpoint. A slow, failed or rejected answer falls back to the fixed line, and the page says which one you see. The wording check is a set of patterns, so it can miss unusual phrasing.
- Tests cover each rule against each failure, reconcile before and after the system returns, the release check, the line check and the API.
- Not included: real telephony, speech recognition, a real order system, sign-in, storage.

```sh
docker build -t mid-call-timeout-recovery . && docker run -p 8080:8080 mid-call-timeout-recovery
```
