# wave-sorter-control

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://wave-sorter-control-demo.tanglement.dev

![shift floor screen at the start of a shift](docs/screenshot.png)

A warehouse shift supervisor has trucks leaving at fixed times and a conveyor that sorts cartons to packing lanes. When a lane jams or orders are released in the wrong sequence, a truck leaves without its freight. This demo predicts which waves of orders will miss their truck, suggests the change that recovers them, and checks a new sorter before it goes live. All orders, equipment and timings are invented and simulated.

## Try it

1. Press **Restart shift**. The clock reads 06:00, three waves will miss, and **Suggested now** offers a fix.
2. Set **Release order** to **Earliest cutoff first**. The headline turns to *Every open wave is predicted to make its cutoff*.
3. Press **Jam lane D2 (20 min)**. All five waves will miss. Set **Flex lane D4** to **Air** and they recover.
4. Press **Run to end of shift**. The headline reads *Shift complete: 0 of 5 waves shipped late*.
5. Open **Site commissioning** and press **Run checkout**: 5 of 7 checks pass. Set **Air divert** to **D2** and **Freight divert** to **D3**, then run it again: 7 of 7.

## Why it is built this way

- A carton is released only when a working lane for its carrier has room. Releasing everything fills the belt with cartons that circle and delay the urgent wave.
- The controller ignores a repeated scan message. Equipment controllers resend when a reply is slow, and one carton must not be diverted twice.
- Finish times are predicted by a model fitted on simulated shifts, and the screen shows its error on shifts it never saw next to the error of simple arithmetic.
- Commissioning tests run the same routing code as the shift floor, so a passed check is a check of the real logic.

## Technical details

- Python 3.11 and FastAPI (`/docs`). React 18 and TypeScript, built with Vite.
- Order release, routing and pack stations are separate services that exchange events on a topic log. In this demo they run in one process, with no external message broker.
- The model is ordinary least squares in plain Python: the slowest carrier lane's remaining work and the time to release what is queued.
- Equipment messages are a simple text format (`SCAN|SC01|7|barcode` in, `DIVERT|D2|barcode` out), not a real PLC protocol.
- Tests: pytest covers carton accounting, release order, jam recovery, model error and every checkout case. CI also type checks and builds the web app.
- Not included: sign-in, a database, real equipment, warehouse management system integration. State is per browser and lost on restart.

```sh
docker build -t wave-sorter-control . && docker run -p 8080:8080 wave-sorter-control
```
