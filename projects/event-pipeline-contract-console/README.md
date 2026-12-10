# event-pipeline-contract-console

A data platform team gets asked three things about any pipeline: is it behind, did the data change
shape, and why does it cost so much. This console answers all three for a set of streaming and batch
pipelines, names the fix, and waits for a person to approve it.

Live: https://event-pipeline-contract-console.demo.tanglement.ai (fictional data, no sign-in)

![The console with a broken data contract selected](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on **Membership events**: a producer release renamed a money field. Two of five
   sample events break the contract, the table shows who reads that field, and on-call gets paged.
2. Press **Ask the model**. It writes the note to the owning team. The line under it says which model
   answered, or why its draft was thrown away.
3. Press **Approve**. The decision is logged; nothing real is changed.
4. Pick **Chat messages to search**, then **Live video viewership**. Both are behind, but they get
   different fixes: the first has room for more consumers, the second needs more partitions first.
5. Pick **Creator earnings rollup**: on time, but its bill nearly tripled because of small files.
6. Under **Data contract**, edit a sample event and press **Check events**.

## Why it is built this way

- Status, paging and the allowed fixes come from tested code, so the same input always gets the same
  answer.
- The model only explains. Code throws away a draft that picks a fix the checks do not allow, or that
  states a number which is not in the facts.
- A new field is allowed. A missing, retyped or out-of-list field is a break.

## Technical details

Python 3.11, FastAPI, one static page, one container. The pipelines, lag figures and costs are
fixed synthetic data in `domain.py`; no broker or warehouse is connected. `engine.py` holds the
contract check, lag arithmetic (consumers beyond the partition count add nothing), cost rule (1.4
times the usual spend) and model-output validation. The eval compares five hand-labelled cases with
the engine and is served at `/api/eval`.

The model call goes through a shared gateway set by `LLM_GATEWAY_URL`. Without it the page writes the
note from a template and says so.

```
pip install -e ".[dev]"
ruff check src tests && pytest -q
uvicorn pipeconsole.api:app --app-dir src --port 8080
```
