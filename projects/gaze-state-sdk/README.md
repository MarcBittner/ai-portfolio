# gaze-state-sdk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://gaze-state-sdk-demo.tanglement.dev

![eye-tracking analysis screen](docs/screenshot.png)

Software that reads a person's attention from their eye movements has to work with very different cameras. A slow webcam or a long blink can leave too little signal to say anything. This demo shows what the viewer was doing only when the signal supports it, and otherwise says why it cannot. All recordings are invented.

## Try it

The free server sleeps when idle, so the first visit can take a minute.

1. The page opens on **Lab tracker, 250 Hz, reading**. All 5 two-second windows read **reading-like**.
2. Under **Camera recording**, choose **Laptop webcam, 30 Hz, reading**. Every window shows **Withheld: sample rate too low**.
3. Choose **Headset, 120 Hz, long blinks and dropouts**. The trace has gaps, and 2 of the 5 windows show **Withheld: too much signal lost**.
4. Under **Client**, choose **Read-only dashboard** and press **Call the API**. The answer is **HTTP 403**, because its token may not send recordings.
5. Choose **Research app** and press **Call the API** again. The answer is **HTTP 200** with the number of samples accepted.

## Why it is built this way

- The signal code is C++ so the same source can run on a device and on a server without a second implementation to maintain there.
- A plain Python version of the same rules is kept for research work. Every analysis runs both and says whether they agree, so a change to one cannot drift unnoticed.
- A window that cannot be judged returns a reason and no state. At 30 Hz a quick eye jump lasts about one sample, so its timing cannot be measured.
- Each client token carries only the access it needs and expires. The server checks both on every request.

## Technical details

- C++17 core bound to Python with pybind11. Saccades and fixations are split by a velocity threshold of 30 degrees per second, then summarised in 2 second windows.
- Python 3.11, FastAPI REST API (`/docs`), JWTs checked for signature, issuer, audience, expiry and scope.
- `POST /v1/sessions/analyze` takes up to 20,000 samples and refuses timestamps that do not increase.
- Tests: pytest covers the core against the reference on every recording, the classification edge cases and the token rules. CI compiles the extension and runs them.
- The times on screen are measured on the server that answers, for the C++ core and the Python version.
- Not included: camera capture, gaze estimation from video, a trained model, a real identity provider (tokens are issued by the demo itself) and a packaged device SDK.

```sh
docker build -t gaze-state-sdk . && docker run -p 8080:8080 gaze-state-sdk
```
