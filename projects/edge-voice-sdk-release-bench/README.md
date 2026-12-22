# edge-voice-sdk-release-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://edge-voice-sdk-release-bench-demo.tanglement.dev

![a proposed release blocked because it breaks the public API](docs/screenshot.png)

A team ships a voice toolkit to handheld devices and factory computers that may never go online. Before partners build on it, someone has to know that an update will not break their code, that a site can activate a license offline and that a device refuses a bad update. This bench checks each of those. The toolkit, devices and keys are invented; the signature checks and version comparison are real.

## Try it
1. On **API compatibility**, pick the release that starts **1.5.0: required codec argument** and press **Check API compatibility**. It is blocked: these changes need version 2.0.0. Press **Misuse it** to see calls in the wrong order return `BAD_STATE`.
2. On **Packages**, pick **linux-aarch64** and press **Build twice**: the two hashes match. Press **Build twice with an unpinned step**: they differ and the release is refused.
3. On **Offline license**, press **Activate HH-001 for a year**, then **Edit the file to extend it ten years**, **Copy another device's license**, **Run past expiry** and **Roll the clock back**. Each is refused with its reason.
4. On **Updates and health**, press **Signed update v13**: 11 devices install it and one is already ahead. Press **Payload altered in transit** or **Signed by another key**: the first wave fails and the other nine are held. **Older version (rollback)** is refused by every device.

## Why it is built this way
- **The version number is checked against the actual changes,** so a minor release cannot break an integrator without being caught.
- **Everything is verifiable on the device,** because a site may never connect. The public key is in the toolkit, the license is bound to the device, and the device remembers the highest day it has seen.
- **A failed update stops its own rollout,** so one bad pack does not reach the whole fleet.

## Technical details
- Python 3.11, FastAPI, one static page, `cryptography` for Ed25519. State is rebuilt on start.
- `apisurface.py` compares API surfaces and enforces one release of deprecation before removal. `packaging.py` builds byte-identical archives and a bill of materials. `trust.py` signs and checks licenses and update packs. `fleet.py` rolls updates out to 12 devices in waves of three.
- Tests cover these four parts and the API.
- Not included: the toolkit itself is a model in Python, not C++ or Android code. No audio, no hardware, no secure key store. Day numbers stand in for dates, and the demo keys protect nothing.

```sh
docker build -t edge-voice-sdk-release-bench . && docker run -p 8080:8080 edge-voice-sdk-release-bench
```
