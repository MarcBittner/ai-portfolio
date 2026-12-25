# Position Alarm Gap Finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://position-alarm-gap-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

A driverless vehicle must know where it is, or raise an alarm when it does not. Fault tests can all
pass while a fault between them moves the vehicle metres away with no alarm. This page finds that
fault, turns it into a test and looks for alarm settings that catch it.

**Live demo: [position-alarm-gap-finder-demo.tanglement.dev](https://position-alarm-gap-finder-demo.tanglement.dev)**

The vehicle, the sensors, the requirements and the numbers are invented.

![Two drift tests pass, and the drifts between them put the vehicle up to 8.7 m off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/position-alarm-gap-finder/docs/screenshot.png)

## Try it

1. Open the page. The filter runs 300 trips for each test, and the checks pass. UWB drift is tested at 0.02 and 0.5 m/s.
2. Press **Look between the tests**. Drifts from 0.038 to 0.32 m/s get past the filter, and the worst trip is 8.7 m off.
3. Press **Add the worst one as a test**. The new test fails, and its text for simulation, hardware in the loop and track is ready to copy.
4. Press **Find settings that pass**. The page tries 64 combinations of two settings. Then press **Use these settings**. The tests pass, and the same trip now gets its alarm in time.
5. Set **Bound grows while one position source is left** to 0.09. Good vehicles now stop on a normal trip. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Between the tests | Tries 25 sizes of a fault, 100 trips each, for UWB drift, UWB jump, wheel slip or a lidar match in the wrong bay |
| Tests | Counts misses against three requirements and says Pass, Fail or Not shown yet |
| Worst trip | Draws the real error, the error the filter claims and the alarm |
| Alarm settings | Seven settings to change by hand, or a search over two of them |
| Judge your own log | Reads your lines of time, true position, estimate, bound and alarm, and tells you if the alarm was missed or late |

## Why it is built this way

- **Middle sizes are the dangerous ones.** A fast drift is thrown away as a bad reading. A very slow one stays under the alert limit. In between, the filter follows the drift and takes it for a wrong wheel size.
- **Two settings close the gap together.** The claimed bound grows while only one position source is left, and a wheel correction that is too large raises the alarm. In the sample, each one alone still leaves misses.
- **A careful alarm has a price.** Settings that catch more faults also stop good vehicles. The search rejects both kinds of failure and picks a passing cell with passing neighbours.
- **Zero misses is not proof.** With 0 misses in 50 trips the real rate could still be 5.8%. The page asks for more trips before it says Pass.
- **The answer is checked on other trips.** The search and the tests use different random numbers, so settings are not confirmed by the trips that chose them.

![The same trip with the new settings, and the combinations that pass](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/position-alarm-gap-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[C++ filter, trip and judge] -->|compiled to WebAssembly| W[Worker in the browser]
  C -->|compiled for the machine| U[C++ checks]
  P[Page in TypeScript] <-->|settings, faults, results| W
  F[FastAPI] -->|page and compiled filter| P
  T[pytest] -->|the same WebAssembly build| C
```

## Stack

| Layer | Choice |
|---|---|
| Filter and simulation | C++20, compiled to WebAssembly |
| Page | TypeScript, built with Vite, no framework |
| Server | Python and FastAPI, serves files only |
| Tests | C++ checks, pytest on the WebAssembly build, Vitest |

## Run it

Needs Docker.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/position-alarm-gap-finder
docker build -t position-alarm-gap-finder .
docker run -p 8080:8080 position-alarm-gap-finder
```

Then open http://localhost:8080.

## Technical details

- **Filter:** an extended Kalman filter along the guideway with three states: position, speed and the scale error of the wheel sensor. The steps are 0.05 s long.
- **Missed alarm:** the position is more than the alert limit off for longer than the time to alarm, and no alarm has come. The first version uses 1 m and 0.5 s.
- **Could be:** the exact binomial upper limit at 95% confidence. 0 of 300 gives 0.99%, which is just under the 1% that the requirements allow.
- **Repeatable:** each trip has a number that starts its random generator, so a failing trip can be run again and gives the same result.
- **Privacy:** trips and logs are computed in the browser and are not sent to the server. Settings and added tests are kept in the browser's storage.
- **Tests:** they cover hand-worked filter steps, the gap, both settings alone and together, false alarms, outside logs and unreadable input.
- **Limits:** the vehicle moves along one line. The search covers the listed tests and ten drift rates. A gap narrower than the steps can stay hidden.
- **Not included:** message delays, real reflections, map errors, and a link to a requirements tool. A real vehicle also needs hardware and track tests.
