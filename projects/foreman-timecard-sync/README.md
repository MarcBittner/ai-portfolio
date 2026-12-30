# Foreman time card

A crew time card for a phone on a jobsite. Type or dictate what the crew did, check the draft lines, confirm, and sync. All names, cost codes and hours are made up.

Live: https://foreman-timecard.demo.tanglement.ai

- A note such as "Ana 8 hours trenching, Ben 6 on pipe" becomes draft lines. Fixed rules read it; there is no AI model.
- A part of the note the rules cannot read is listed with the reason.
- Cards wait in the browser while the signal switch is off.
- A card sent again after a lost reply is not added twice.
- A figure the office changed in the meantime is shown as a conflict, and you choose.
- A worker's day cannot go above 16 hours.

The server keeps nothing: the queue and the office copy live in the browser, and `/api/sync` merges what it is sent. The signal switch stands in for real loss of signal. The page is not a native app.

## Run

```
pip install -e ".[dev]"
uvicorn tcard.api:app --port 8080
pytest
```
