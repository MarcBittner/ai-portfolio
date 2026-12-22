# shuttle-interface-commissioning

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://shuttle-interface-commissioning-demo.tanglement.dev

![commissioning desk screen](docs/screenshot.png)

An automated pallet warehouse cannot open until the business system, the warehouse software and the shuttle controller agree on every pallet. The person running that integration has to prove it, find the broken link when it fails, and record the change. This desk runs the acceptance tests, shows each message between the four systems, and blocks go-live until all tests pass. The site and all data are invented, and the systems are simulated.

## Try it

1. Press **Reset commissioning**, then **Run acceptance tests**. Both factory tests (FAT) pass, five site and user tests fail, and the banner reads **Go-live: blocked**.
2. In the **SAT-01** row press **Open trace**. The highlighted message shows the controller was sent to aisle 3, level 1 when the task said aisle 1, level 3.
3. Press **Apply CR-102**. Every result turns to **re-test**, because the configuration changed.
4. Open the traces for **SAT-02**, **SAT-03** and **UAT-01** and press **Apply CR-103**, **Apply CR-104** and **Apply CR-101**.
5. Press **Run acceptance tests** again. All seven pass and the banner reads **Go-live: ready**. **Interface requirements document** now shows the new rules.

## Why it is built this way

- The factory tests pass on the first run: light pallets, and a slot whose aisle and level are equal. That hides two faults, which is why site tests use real slots and heavy loads.
- A change request switches a real rule in the message path. A test turns green only because the messages changed.
- Any change marks all earlier results for re-test, so go-live cannot rest on evidence from an old configuration.
- The requirements document is generated from the same configuration the tests run against, so it cannot drift from it.

## Technical details

- Python 3.11, FastAPI REST API with JSON (`/docs`), PostgreSQL through psycopg with parameterised SQL, plain HTML, CSS and JavaScript.
- `pipeline.py` simulates one pallet move from ERP to WMS to WCS to PLC and back. It is deterministic, so every run gives the same result.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest for the pipeline, and for the API against a real PostgreSQL, run in CI.
- Not included: a real PLC, OPC UA or MQTT connection, a real ERP or WMS, sign-in.

```sh
docker build -t shuttle-interface-commissioning . && docker run -p 127.0.0.1:8080:8080 shuttle-interface-commissioning
```
