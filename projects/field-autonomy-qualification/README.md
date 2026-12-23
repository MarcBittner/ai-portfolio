# field-autonomy-qualification

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://field-autonomy-qualification-demo.tanglement.dev

![release decision table for an operator-free obstacle stop](docs/screenshot.png)

A tractor that tills with nobody in the cab has to stop for a person, and it must not stop so often that a grower gives up on it. This demo takes that one feature from sensor choice to release limits to problems found in the field. All data is invented.

## Try it

1. Read **2. Release decision**. The starting design says **Release with operating limits**: only clear daylight is operator-free, and each other condition says why.
2. Press **Compare sensor sets**. You see the best speed and frame count for three sensor sets, with added cost per machine.
3. In the row **Stereo cameras + radar + thermal**, press **Use this design**. Dust, residue and low sun become operator-free. Night stays supervised because it has only 18 field hours.
4. Under **4. Field issues**, press **Write requirement** on **FI-34**. The issue becomes a measurable requirement with a test method and a result of **Pass**.
5. Set **Sensors** to **Stereo cameras + radar**, press **Evaluate design**, and FI-34 turns to **Fail**. Press **Download concept of operations and test plan** to get the written plan.

## Why it is built this way

- Verdicts are calculated from stop distance, false stop rate and field hours. Nobody types in a status.
- Waiting for more camera frames cuts false stops but lengthens the stop distance, so both limits are checked together.
- Field hours are their own gate. A good margin in a condition that was barely driven is not evidence.
- A field issue only closes as a requirement with a number and a test method, so the next design is checked against it.

## Technical details

- Python 3.11 and FastAPI, one static page, no database. The server keeps no state.
- `model.py` holds the invented sensor figures and the stop distance formula: reaction time at speed, plus braking, plus clearance.
- `release.py` gives the verdicts and searches speed and frame count for each sensor set. `issues.py` and `document.py` hold the field requirements and the written plan.
- Tests cover the stop distance, each verdict path, the field hours gate, the trade study and the API.
- Not included: real sensor data, a hazard analysis, a safety integrity rating or sign-in. This is not a safety case and claims no compliance with any standard.

```sh
docker build -t field-autonomy-qualification . && docker run -p 8080:8080 field-autonomy-qualification
```
