# mammography-ai-go-live-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://mammography-ai-go-live-desk-demo.tanglement.dev

![go-live desk screen](docs/screenshot.png)

A team that installs breast imaging AI at hospitals and clinics has to know which sites can go live, what blocks the others, and who has time to fix it. This desk runs the checks for each site, explains the site's error log, and shows each engineer's week. All sites, people and data are invented.

## Try it

1. Press **Reset sample data**. The top line shows 8 implementations in progress, 6 blocked, 2 cleared and 1 engineer over capacity.
2. Click **Lakeside Breast Center**. Under **Go-live checks**, two rows read **Fail**: the order does not match the images, and routing does not reach the gateway.
3. Press **Diagnose log**. You see the two causes, the log line each came from, and the next step.
4. Press **Apply fix and rerun** on one failing row, then on the other. The site changes to **Go**.
5. Click **Harbor Imaging Group**, choose **Priya** under **Assigned engineer**, then press **Draft customer update**. No engineer is over capacity now, and you get a note that names the open item. Nothing is sent.

## Why it is built this way

- A verdict comes from the checks, never typed in. A site is **Go** only when every check passes.
- The image and order checks read real DICOM and HL7 messages, so they fail for the same reasons an interface fails.
- The log is read by fixed rules that cite line numbers. An engineer can check every finding in seconds.
- A language model writes the customer note and code checks it. A draft that drops an open item, or calls a blocked site ready, is replaced by the standard template, and the screen says which one you are reading.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), pydicom, plain JavaScript front end.
- Each site has a four view mammography study built as DICOM header objects (no pixel data) and an HL7 v2 order. The checks cover views, image type, transfer syntax, accession match, AE title, peak uplink need and data region.
- On-premise sites also get a list of what still blocks a move to cloud.
- Certificate failures, gateway logs and the fixes are simulated. There is no live DICOM network connection.
- State is in memory. It resets on restart, and visitors share it.
- Tests: pytest for the checks, log rules, note checks and API.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, storage, real PACS or interface engine connections.

```sh
docker build -t mammography-ai-go-live-desk . && docker run -p 8080:8080 mammography-ai-go-live-desk
```
