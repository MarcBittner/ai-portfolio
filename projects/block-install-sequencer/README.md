# Block install sequencer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://block-install-sequencer.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

Work orders for installing one solar block: torque tube by a crew, modules by a rover, then an
inspection. The page says which order can be sent now and, if not, why: wind reading too old,
wind stow, people and a rover in the same row, both rovers busy, or the step before not done.

**Live demo: [block-install-sequencer.demo.tanglement.ai](https://block-install-sequencer.demo.tanglement.ai)**

The block, crews, rovers and wind limits are made up. No hardware is connected: the buttons stand in
for the messages that field apps, rovers, a weather station and site controls would send.

## How it works

- Every change is a message with an id, a source, a type and a version. A wrong source, version or
  field is refused and the field is named.
- A repeated id changes nothing. A report that arrives before its order was sent or started is refused.
- The board is the fold of the accepted messages, so it can be rebuilt from the log and compared.
- The server keeps nothing: the page sends its own log with each message.

## Stack

Python and FastAPI, plain HTML and JavaScript.

## Run it

```
pip install -e '.[dev]'
pytest -q
uvicorn blockseq.api:app --port 8080
```
