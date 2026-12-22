# edge-voice-sdk-core

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://edge-voice-sdk-core-demo.tanglement.dev

![release desk for the voice SDK](docs/screenshot.png)

A team that ships a voice toolkit to device makers has to keep their apps working after every release, on handhelds and plant computers that never reach the internet. This demo is a small compiled version of such a toolkit: it finds where speech starts and ends in a stream of audio, refuses a release that would break an existing app, and checks licenses and language packs on the device. The audio, devices and keys are invented, and no words are recognised.

## Try it

1. In **1. Stream audio through the C++ core**, press **Stream clip**. The table lists two `speech_start` and `speech_end` pairs, and the line above it shows that feeding audio before start returned `E_BAD_STATE`.
2. Choose **One command with a short pause** and press **Stream clip**: one utterance. Set **End of speech after** to 100 ms and press it again: the pause now splits it into two.
3. In **2. Can we ship this build to partners?**, press **Check this build** (release ALLOWED), then **Check a build with a moved field** (release BLOCKED: the 1.0 program now hears nothing).
4. In **3. Offline license and language packs**, press **Someone edits the file to add ten years**, then **Pack damaged in transit**. Both are refused, and pack v12 stays active.
5. In **4. Packages and inference backend**, press **Pick backend**. The device has an NPU but the model does not ship for it, so it runs on CPU.

## Why it is built this way

- **A C interface over C++.** Java, Kotlin and Python can all call it, and it stays binary compatible when the C++ inside changes.
- **Each settings structure carries its own size.** An app built against version 1.0 keeps working when 1.1 adds a field at the end.
- **The release check runs a real old program,** because a list of function names cannot see a field that moved.
- **Licenses and packs are signed and checked on the device,** because the site may never connect.

## Technical details

- C++17 core behind a C API (`include/evsdk/`), exported symbols limited by a linker version script.
- Interfaces: a JNI layer with a Java class (`jni/`, `java/`) and a Python `ctypes` binding. The web page is FastAPI calling that binding.
- `evsdk_trust` checks Ed25519 signatures and SHA-256 digests with OpenSSL.
- `tools/package.py` builds x86-64 and Arm64 Linux packages twice each with a file list (SBOM) and compares them byte for byte.
- CI compiles with warnings as errors and runs C++ tests, JNI tests on a desktop JVM with `-Xcheck:jni`, and pytest for the streaming, release, license, pack and package paths.
- Not included: speech recognition or any model, real audio capture, GPU or NPU execution (only the selection rule), a secure key store, and an Android NDK build. `CMakeLists.txt` has the Android targets but they have not been built.

```sh
docker build -t edge-voice-sdk-core . && docker run -p 8080:8080 edge-voice-sdk-core
```
