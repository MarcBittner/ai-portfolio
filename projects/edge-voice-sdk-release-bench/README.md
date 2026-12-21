# edge-voice-sdk-release-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A release bench for an on-device voice SDK that ships to rugged handhelds and industrial PCs at sites with no internet. It answers the questions a release owner has to settle before a partner integrates on their own: did the public API break, does the package build the same way twice, can a site activate a license offline, and will a device refuse an update that is altered, signed by someone else, older than what it has or too new for its SDK.

**Live:** https://edge-voice-sdk-release-bench-demo.tanglement.dev. The SDK, the fleet and the keys are invented; the checks are real (Ed25519 signatures, byte-identical archives, a semantic-version diff).

## Try it in three minutes

1. **API compatibility.** SDK 1.4.0 is released. Pick *1.5.0: required codec argument...* and press **Check**: blocked. The release is numbered as a minor but changes a parameter type, adds a required argument, changes a return type and removes an error code, so it needs 2.0.0. Pick the additive 1.5.0 and it passes. Pick *removes Stream.close, never deprecated*: blocked by the deprecation policy, while removing the function deprecated since 1.3.0 passes as a major. Below, press **Misuse it** to see calls in the wrong order return `BAD_STATE` without corrupting the stream.
2. **Packages.** Pick `linux-aarch64` and press **Build twice**: the same hash both times. Press **Build twice with an unpinned step**: the hashes differ and the release is refused. The bill of materials lists every bundled component and licence. Untick the NPU and GPU backends and press **Select backend**: the device falls back to CPU.
3. **Offline license.** Press **Activate**: the device's request code goes in, a signed license comes out. Then edit the file to extend it, copy another device's license, run past expiry, or roll the clock back; each is refused with its reason.
4. **Updates and health.** Push the signed update to 12 devices in waves of three: 11 install and one is already ahead. Push an altered, wrongly signed, older or too-new update: the first wave fails and the other nine are held. The health table flags an expired license, a rolled-back clock and an overheating handheld.

## Why it is built this way

An integrator who builds on an SDK needs a promise that a minor release will not break them, so the version number is checked against the actual change set rather than trusted. A site that never connects needs everything verifiable on the device: the vendor public key is in the SDK, the license is bound to the device and day-counted against the highest day the device has seen, and every pack carries a signed manifest with its hash, version and minimum SDK. A failed update stops its own rollout.

## Technical details

- Python 3.11, FastAPI, one static page, no database; `cryptography` for Ed25519. State is rebuilt on start. Container: `Dockerfile`, `$PORT`, `GET /health`, 128 MB. The demo vendor and rogue keys are derived from fixed strings so results are stable; they protect nothing.
- `apisurface.py`: the 1.4.0 surface (functions, streams, types, error codes), `diff` classifies each change as patch, minor or major (removed or retyped parameter, new required parameter, optional made required, changed return type, removed field or error code are major; new symbols, optional parameters and error codes are minor), compares the required bump to the declared version and enforces one release of deprecation before removal. Lifecycle table: created, ready, streaming, draining, closed.
- `packaging.py`: tar with sorted names, zero mtime and owner, gzip with zero mtime, so the same inputs give the same bytes. A target table (Android arm64-v8a, Linux aarch64, Linux x86_64, OCI container) lists backends in preference order. CycloneDX 1.5 style bill of materials.
- `trust.py`: licenses and pack manifests are canonical JSON signed with Ed25519. Update checks run in order: signature, payload hash, version newer than installed, SDK at least `min_sdk`.
- `fleet.py`: 12 devices, waves of three, a failed non-rollback result in a wave holds later waves. Health combines license state, temperature and wake-word false accepts.
- Endpoints: `GET /health`, `/api/config`, `/api/surface`, `/api/compat/{candidate}`, `POST /api/session`, `/api/package/{target}`, `POST /api/backend`, `POST /api/activate`, `/api/fleet`, `/api/rollout/{variant}`.
- Limits: the SDK is a model, not C++ code; there is no real audio, no NDK build and no hardware; day numbers stand in for dates; there is no hardware-backed key store or secure boot.
- Tests: `./run.sh setup && ./run.sh test`.
