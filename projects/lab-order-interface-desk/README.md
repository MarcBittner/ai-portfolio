# lab-order-interface-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://lab-order-interface-desk-demo.tanglement.dev

![held orders and results with the reason and owner for each](docs/screenshot.png)

A diagnostic lab takes test orders from hospitals that run Epic and sends the results back. When a message gets stuck, a patient waits, and someone has to know why and who fixes it. This desk shows each held message with its cause and owner, says whether the next hospital can go live, and writes the weekly status from the same facts. The hospitals, patients and messages are invented.

## Try it

1. Press **Reset sample data**. The top shows **6** messages on hold, the next hospital **NOT READY** and **2** overdue items.
2. Press **M1003**. Its test code is not mapped. Under the table choose **MRD-BLOOD (blood)** and press **Add mapping and replay**. M1003 and M1007 are both delivered.
3. Press **M1005**, then **Send back to the site**, then **Receive corrected message**. The order now has its provider and is delivered.
4. Press **Go-live readiness**. Lakeshore Health has one failing line. Press **Sign off** on **Support handoff accepted** and it turns to **GO**.
5. Press **Risks and status**, then **Write status update**. The text lists what is still held, what blocks the next go-live and what is late.

## Why it is built this way

- Readiness is calculated from test codes, held messages, overdue items and sign-offs. Nobody can type a status that disagrees with the traffic.
- Each cause allows one kind of fix. A missing provider goes back to the hospital; the lab does not fill it in.
- One mapping change replays every order it was blocking, and is written to the change log.
- The status update is assembled by code, so every line in it can be traced to a record on screen.

## Technical details

- Python 3.11 and FastAPI, with a plain HTML and JavaScript page.
- Reads HL7 v2.5.1 `ORM^O01` orders and `ORU^R01` results: field numbering, components and the checks on `ORC` and `OBR`.
- State is held in memory, shared by all visitors and reset on restart.
- Tests: pytest covers the parser, each hold reason, each fix, readiness and the API.
- Not included: a connection to Epic or an interface engine, MLLP transport, sign-in.

```sh
docker build -t lab-order-interface-desk . && docker run -p 8080:8080 lab-order-interface-desk
```
