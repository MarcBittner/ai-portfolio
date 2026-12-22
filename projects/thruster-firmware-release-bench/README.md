# thruster-firmware-release-bench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://thruster-firmware-release-bench-demo.tanglement.dev

![bench screen with a blocked change](docs/screenshot.png)

A team building unmanned vehicles has to know whether a firmware change is safe before it goes on the vehicle, and who may get a copy. This bench builds the changed code, tests it against a simulated thruster motor, and blocks the release when a limit is broken. The vehicle, data and people are invented.

## Try it

1. Leave **Acting as** on **Firmware engineer**, set **Change** to **Faster throttle response** and press **Run CI**. The run is blocked: motor current peaks above the 46 A limit.
2. Set **Change** to **main (no change)** and press **Run CI**. Every check passes. Under **Build**, the three targets say **reused**.
3. Press **Approve release**. It is refused, because a firmware engineer may not approve.
4. Set **Acting as** to **Overseas contractor (not a U.S. person)** and press **Download motor_ctrl (controlled)**. It is refused as export-controlled.
5. Set **Acting as** to **Test engineer** and press **Approve release**. A signed release manifest appears, and the **Audit log** shows each attempt.

## Why it is built this way

- The controller is real C, compiled by the pipeline and driven by the bench, so a bad change fails on what the code does.
- A target is rebuilt only when its source, headers, settings or compiler change. Unchanged targets come from the cache.
- Access is refused unless a rule allows it. The person who started a run cannot approve it, even with the right role.
- Each audit entry carries the hash of the one before it, so an edited entry shows.

## Technical details

- Python 3.11 and FastAPI (`/docs`), C firmware built with gcc, plain HTML and JavaScript.
- The thruster is a numerical model of a motor and propeller. There is no physical hardware in the loop.
- `python -m benchgate <change>` runs the same pipeline from any CI system and exits 1 when the release is blocked. Changes: `main`, `throttle`, `windup`, `quiet`, `frame`, `battery`.
- Tests (pytest): each change's verdict, cache reuse, input bounds, approval and download rules, audit chain.
- Not included: sign-in (the role is picked on screen), durable storage (runs reset on restart and visitors share them), key management (the signing key is made at start).

```sh
docker build -t thruster-firmware-release-bench . && docker run -p 8080:8080 thruster-firmware-release-bench
```
