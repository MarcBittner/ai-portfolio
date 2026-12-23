# field-track-relay

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://field-track-relay-demo.tanglement.dev

![map and adapters with three reports delivered and three still waiting on a thin link](docs/screenshot.png)

A forward team has a drone detector, a terrain survey and an identity checkpoint. Each one reports in its own format, and the link back drops. This relay turns all three into one map picture, keeps reports on the device until the link can carry them, and writes up what the product team needs to hear. All data is invented.

## Try it

1. Press **Reset exercise**, then **Receive field reports**. The screen reads "6 reports received, 2 rejected": the drone detector has started sending `lat_e7` and `lon_e7`.
2. Under **Adapters**, **Drone detector**, set **Latitude field** to `lat_e7`, **Longitude field** to `lon_e7` and **Divide by** to `10000000`. Press **Save and replay**. Both reports join the queue.
3. Press **Send over link** while **Link** is **Down**. Nothing leaves. Choose **Thin** and press it again: urgent reports go first and the rest wait.
4. Choose **Up** and press **Send over link**. The map turns green. Press **View** on report 5 to see what the device sent, the map client XML and the gRPC message.
5. Type a need under **What they need**, press **Add note**, then **Download field report**. It lists delivery and waiting time per device, the adapter change and the note.

## Why it is built this way

- Each report is written to disk before anything is sent, so a dead link or a restart loses nothing.
- Field names and scale are settings, not code, because a changed device format has to be fixed on site. Held reports are replayed, not asked for again.
- A position outside the valid range is rejected. A wrong scale shows up as an error, not as a marker in the wrong country.
- A thin link has a byte limit per send, and urgent reports spend it first.

## Technical details

- Python 3.12, FastAPI, SQLite, gRPC with Protocol Buffers (`proto/track.proto`), plain HTML and JavaScript.
- Devices post to `POST /api/v1/reports` (`/docs`). Output is Cursor on Target 2.0 XML and a gRPC `TrackService.Publish` call.
- The gRPC receiver is a stand-in that runs inside the same process. The XML is built but not sent to a map server.
- Tests cover adapter replay, bad scale, link states and priority, XML and gRPC positions, duplicates, restart and the field report. CI runs them with ruff.
- Not included: sign-in, encryption in transit, a real radio link, automatic sending on a timer.

```sh
docker build -t field-track-relay . && docker run -p 8080:8080 field-track-relay
```
