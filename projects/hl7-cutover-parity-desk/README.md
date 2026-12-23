# hl7-cutover-parity-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://hl7-cutover-parity-desk-demo.tanglement.dev

![replay differences for the admits and transfers feed](docs/screenshot.png)

A hospital is replacing its old interface engine with InterSystems HealthConnect and has to know that nurses, the lab and radiology will still get what they rely on. This desk replays HL7 messages through the new mappings, compares each field with what the old engine sent, and allows go-live only when every difference is fixed or accepted and every feed is signed off. The hospital, patients and messages are invented.

## Try it

1. On **Admits and transfers**, press **Apply mapping fix** on both cards, **PID-3** and **PV1-3**. Each card disappears as its rule is switched on.
2. On the remaining **MSH-3** card, press **Accept as intended**. The feed now reads **Ready to sign** and **4 of 4 messages match**.
3. Press **Sign off this feed**.
4. Do the same for **Lab results** and **Imaging orders**. The verdict changes from **NO GO** to **GO**, and the **Cutover note for the hospital** lists every rule applied and every change accepted.
5. Under **Try your own message**, press **Transform** to see what the new mapping sends. Press **Start over** to reset.

## Why it is built this way

- The comparison is against what the old engine actually sent, field by field, so a mapping cannot pass just because its message is valid HL7.
- A defect can only be fixed. Accepting with a reason is offered only for a change that is meant to happen, and the server enforces it.
- Each difference is described by what it does to patient care, because the hospital has to decide, and a field number alone does not tell them.
- The mappings are ObjectScript data transforms. The web app runs a small Python copy of them, and tests hold the copy to output recorded from InterSystems IRIS.

## Technical details

- InterSystems ObjectScript transforms (`Ens.DataTransform`) in `iris/Cutover`.
- Python 3.11, FastAPI, one static HTML page. One Docker image. No database: your choices stay in the browser page and reloading clears them.
- `iris/verify.sh` runs the transforms on InterSystems IRIS for Health Community in Docker and compares the output with `tests/iris_output.json`. It is run by hand, not in CI.
- Tests: pytest, run in CI. They cover parity with the recorded IRIS output, the sign-off rules and bad input.
- Not included: a live HealthConnect production, MLLP connections, routing rules, sign-in.

```sh
docker build -t hl7-cutover-parity-desk . && docker run -p 8080:8080 hl7-cutover-parity-desk
```
