# bas-points-submittal-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bas-points-submittal-desk-demo.tanglement.dev

![submittal review with findings and vendor comments](docs/screenshot.png)

A controls engineer on a data center job has to turn a sequence of operations into a points list, pick a controller that can take those points, check that the vendor's sensors and drives match, and prove every point works before handover. This desk does that for a cooling unit, a pair of chilled water pumps and the power monitoring in one data hall. The project, parts and data are invented.

## Try it

1. Press **Reset sample project**, then open **1. Points and controller** for **CRAH-01**. You see the sequence of operations and 15 points, each tied to a clause.
2. Press **Select DC-8**. It reads **Does not fit**: too few inputs and outputs, and no Modbus RTU. Press **Pick smallest fit** and **DC-12** reads **Fits**.
3. Open **2. Submittal review**. Revision A reads **Revise and resubmit**, with a comment for the vendor on each problem: a wrong sensor range, a wrong signal, a missing leak detector, a drive on the wrong protocol.
4. Press **Load vendor resubmittal (rev B)**. It reads **Approved**.
5. Open **3. Checkout and punch list**. Type a **Field note** on **LEAK** and press **Fail**. It appears on the punch list and in the progress report. **Download points schedule (CSV)** carries the result.

## Why it is built this way

- One points schedule drives the controller check, the submittal review, the checkout and the export, so they cannot disagree.
- A controller fits only with 15% spare on each I/O type and every protocol the points need. A tight panel is found on paper, not on site.
- The review is plain rules, not a language model. Each finding names the point, the reason and the sequence clause, so an engineer can check it.
- A wide range is a note for a transmitter, because it costs resolution. It is not for a thermistor, which has a fixed curve.

## Technical details

- Python 3.11 and FastAPI (API docs at `/docs`), with a plain HTML and JavaScript page. No database.
- Points, controllers and submittals are in `src/pointsdesk/data.py`; the checks are in `src/pointsdesk/rules.py`.
- Tests: pytest covers clause tracing, controller selection, each review finding, the punch list and the export.
- Data is held in memory, resets on restart, and visitors share it.
- Not included: live BACnet or Modbus communication, drawing files, sign-in.

```sh
docker build -t bas-points-submittal-desk . && docker run -p 8080:8080 bas-points-submittal-desk
```
