# Edge Voice SDK Release Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://edge-voice-sdk-release-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team ships a voice toolkit to handheld devices and factory computers that may never go
online. Before partners build on it, someone has to know that an update will not break their
code, that a site can activate a license offline and that a device refuses a bad update. This
bench checks a model of each.

**Live demo: [edge-voice-sdk-release-bench-demo.tanglement.dev](https://edge-voice-sdk-release-bench-demo.tanglement.dev)**

The toolkit, devices and keys are invented. The signature checks are real.

![A proposed release blocked because its number does not match its changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-voice-sdk-release-bench/docs/main.webp)

## Try it

1. On **API compatibility**, pick the release that starts "1.5.0: required codec argument" and press **Check API compatibility**. It is blocked: the changes need a major release. Press **Misuse it** to see calls in the wrong order return "BAD_STATE".
2. On **Packages**, pick "linux-aarch64" and press **Build twice**: the two hashes match. Press **Build twice with an unpinned step**: they differ.
3. On **Offline license**, press **Activate HH-001 for a year**, which is accepted. Then press **Edit the file to extend it ten years**, **Copy another device's license**, **Run past expiry** and **Roll the clock back**. Each of these is refused with its reason.
4. On **Updates and health**, press **Signed update v13**: 11 devices install it, and one that is already on a newer version counts as failed. Press **Payload altered in transit**: the first wave of three fails and the other nine are held.

## Screens

| Screen | What it does |
|---|---|
| API compatibility | Compares a proposed release with 1.4.0, and runs a list of up to 40 stream calls through a state machine |
| Packages | Builds a package for one of four targets twice, lists its components and picks a backend |
| Offline license | Issues a signed license and checks it under five situations |
| Updates and health | Rolls a signed model pack out to 12 devices and lists their health and alerts |

## Why it is built this way

- **The release number is compared with the changes found.** A removed function, parameter or field, or a changed return, parameter or field type, needs a major release, and removing a function or stream not deprecated earlier is blocked. The limit: the deprecation rule covers only functions and streams, and some changes, such as the order of parameters or a function turned into a stream, are not compared.
- **A license is signed and names a device.** The check verifies an Ed25519 signature, then the device, the clock and the expiry day. A change to the signed details, or a check on a device the license does not name, is refused. The limit: the demo takes the highest day seen from the request, and a device id containing `|` is cut there.
- **A failed wave holds the later waves.** Devices are updated three at a time. A signature, hash or toolkit version failure in a wave stops the next one. The limit: the failing wave is tried in full, and an older version is refused without stopping the rollout.
- **A build is compared with a second build by hash.** File order, dates and owners are fixed in the archive. The limit: the package holds generated stand-in files, not compiled code, and the "unpinned step" adds one fixed file to stand for a time stamp.

![A tampered update stopped after the first wave](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-voice-sdk-release-bench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[apisurface.py diff and call states]
  A --> P[packaging.py archives and component list]
  A --> T[trust.py licenses and packs]
  A --> F[fleet.py waves and health]
  F --> T
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Signing | The cryptography library, Ed25519 |
| Page | One static HTML file with its own script |
| Tests | pytest, with Ruff as the linter |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/edge-voice-sdk-release-bench
./run.sh setup
. .venv/bin/activate
./run.sh test
./run.sh serve   # http://localhost:8140
```

## Technical details

- **Releases:** there are four proposed releases, written into `apisurface.py`. You can pick one but not write your own.
- **Component list:** the bill of materials is a fixed JSON list labelled CycloneDX, with the package's SHA-256. It is not read from the files in the package.
- **Keys:** the demo signing keys are derived from text in the source. They protect nothing.
- **Days:** day numbers stand in for dates.
- **Privacy:** there is no sign-in, and the app keeps nothing between requests, so each rollout starts from the same fleet.
- **Tests:** they run Ruff, then check the comparison, packages, licenses, packs, rollout, health and API.
- **Not included:** a real toolkit in C++ or Android code, audio, hardware and a secure key store.
