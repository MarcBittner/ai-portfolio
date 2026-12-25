# Edge Voice SDK Core

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://edge-voice-sdk-core-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C ++ 17](https://img.shields.io/badge/C%2B%2B-17-00599C?logo=cplusplus&logoColor=white)](https://isocpp.org/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team that ships a voice toolkit to device makers has to keep their apps working after each
release, on handhelds and plant computers with no internet. This demo is a small compiled
toolkit of that kind: it finds the stretches of loud sound, tests a release against an
older program, and checks licenses and language packs on the device.

**Live demo: [edge-voice-sdk-core-demo.tanglement.dev](https://edge-voice-sdk-core-demo.tanglement.dev)**

The audio, devices and keys are invented. No words are recognised.

![The release desk with a streamed clip and a release check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-voice-sdk-core/docs/main.webp)

## Try it

1. In **1. Stream audio through the C++ core**, press **Stream clip**. The table lists two "speech_start" and "speech_end" pairs, and the line above shows that feeding audio before start returned "E_BAD_STATE".
2. Choose **One command with a short pause** and press **Stream clip**: one utterance. Set **End of speech after** to 100 and press it again: the pause now splits it into two.
3. In **2. Can we ship this build to partners?**, press **Check this build**, which is allowed. Then press **Check a build with a moved field**: blocked, because the 1.0 program now hears nothing.
4. In **3. Offline license and language packs**, press **Someone edits the file to add ten years**, then **Pack damaged in transit**. Both are refused.
5. In **4. Packages and inference backend**, press **Pick backend**. With the preset choices it says "runs on CPU".

## What it does

| Part | What it does |
|---|---|
| Stream audio through the C++ core | Feeds a generated clip in chunks and lists the start, partial and end events with a waveform |
| Can we ship this build to partners? | Runs a 1.0 program against the new or the broken library |
| Offline license and language packs | Five license cases and four pack cases, each checked by the C++ library |
| Packages and inference backend | Lists built packages with their digest, and picks CPU, GPU or NPU |

## Why it is built this way

- **Cutting the audio into different chunk sizes gives the same events.** The library collects samples into 20 ms frames and decides frame by frame. The limit: it measures loudness, not speech, so lowering the threshold far enough turns background noise into an utterance.
- **A program built with the 1.0 settings block still starts.** The block carries its own size, and the library copies only what the caller sent, so the newer threshold field keeps its default. The limit: this covers the settings block. The health report, added later, must be passed at full size.
- **The release check runs a 1.0 program, not only a list of names.** A release is blocked if a 1.0 function is missing or that program exits with an error. The limit: the program checks that its calls succeed and that it counts two utterances, and one that hangs gives a server error, not a verdict.
- **Licenses and packs are checked on the device.** The C++ library verifies an Ed25519 signature before it reads the contents, with no network call. The limit: the app must remember the latest day and installed version itself. The demo passes fixed values, so each button is a fresh check.

![A release blocked because the old program hears nothing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-voice-sdk-core/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A -->|ctypes| C[libevsdk C++ core]
  A -->|ctypes| T[libevsdk_trust]
  A -->|runs| O[client-1.0]
  O --> C
  J[Java class] -->|JNI| C
  T --> S[OpenSSL]
```

## Stack

| Layer | Choice |
|---|---|
| Core | C++17 behind a C API |
| Checks | OpenSSL for signatures and SHA-256 |
| Bindings | Python ctypes, and a Java class over JNI |
| Web | FastAPI, Uvicorn, one static HTML page |
| Tests | C++ and Java test programs, pytest |

## Run it

Needs Linux, g++ with OpenSSL headers, and Python 3.11 or later.

```bash
cd projects/edge-voice-sdk-core
./build.sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python tools/package.py dist
uvicorn evsdkdemo.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Exports:** a linker version script exports only names starting with `evsdk_` from the core library.
- **Packages:** `tools/package.py` builds each package twice with a file list (SBOM) and compares the two. The x86-64 package builds with g++. The Arm64 one is skipped unless the cross compiler is installed.
- **Keys:** the demo signing keys are written into the source. They protect nothing.
- **Privacy:** there is no sign-in and the app stores nothing between requests. Audio is generated, and no microphone is used.
- **Tests:** `ci.sh` compiles the C++ test with warnings as errors, runs it and runs the Java test with `-Xcheck:jni` on a desktop JVM. The Python tests run with `pytest`.
- **Not included:** speech recognition or any model, real audio capture, running on a GPU or NPU (only the selection rule), a secure key store, and an Android build. `CMakeLists.txt` has Android targets that were not built.
