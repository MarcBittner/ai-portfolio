# estop-requirements-trace

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://estop-requirements-trace-demo.tanglement.dev

![requirements table showing seven of ten verified by a test](docs/screenshot.png)

People work next to machines that drive themselves or are driven remotely, so the emergency stop has to be fully specified before anyone builds it. This demo holds the requirements for a wireless emergency stop, shows which are proven by a test, and shows what a proposed change would break. The requirements and data are invented. It is a software simulation, not a certified safety system.

## Try it

1. Read **1. Traceability and coverage**. 7 of 10 requirements are verified by a passing test, and the remote control feature has no unhappy path, safety or security requirement.
2. Under **2. Impact analysis**, keep **Heartbeat ms** at 250 and press **Analyse change**. The worst-case stop after link loss goes from 430 to 1030 ms and test TC-02 fails.
3. Under **3. Trade study**, press **Compare options**. It recommends a 50 ms heartbeat with a stop after 6 missed frames, and lists every option with its stop time and nuisance stops per hour.
4. Under **4. Check a draft requirement**, press **Check** on the sample sentence. It is rejected: no "shall", no pass or fail line and no measurable limit.

## Why it is built this way

- A requirement counts as verified only when its test runs and passes. Status is never typed in.
- The same test cases run against a changed design, so impact analysis reports real failures instead of a list of guesses.
- The draft check is plain rules. The same sentence always gets the same findings, and each one says what to fix.

## Technical details

- Python 3.11 and FastAPI, one static page, no database.
- `receiver.py` is the simulated receiver: powers on stopped, watches the heartbeat, latches a stop and accepts only authenticated, sequenced frames.
- `cases.py` and `analysis.py` hold the test cases, the trace matrix (with CSV export), the trade study and the wording checks.
- Tests cover the coverage gaps, both kinds of broken design, the exact link-loss timeout, the recommendation, the wording checks and the API.
- Not included: a requirements management tool, real radio or hardware, and sign-in. The trade study assumes frames are lost independently. Real radio loss comes in bursts.

```sh
docker build -t estop-requirements-trace . && docker run -p 8080:8080 estop-requirements-trace
```
