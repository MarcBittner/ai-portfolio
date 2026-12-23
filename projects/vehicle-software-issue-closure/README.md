# vehicle-software-issue-closure

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://vehicle-software-issue-closure-demo.tanglement.dev

![release readiness screen](docs/screenshot.png)

A quality engineer on a low-volume vehicle has to say whether a new powertrain software package can be released. This screen shows which software issues still block it, whether the test evidence really closes them, and what risk would ship with the car. The vehicle programme and all data are invented.

## Try it

1. Press **Reset sample data**. The top box reads **Hold** and names the two issues blocking release.
2. In the issue table press **PWT-104 Torque drops out during a full-load upshift**, then **Request closure**. It is refused: the passing run was on the old build and one regression check has not been run.
3. Under **Test validation request** choose **Build** 4.7.0 and **Setup** Vehicle, enter **Torque gap (ms)** 45 and **Peak jerk (m/s3)** 10, and press **Add run**.
4. Next to **Launch control start** press **Mark passed**, then **Request closure**. The issue is now closed.
5. Press **CAL-117 Pedal response feels delayed after a cold start**, type a sentence in **Known limitation statement** and press **Accept as known limitation**. The top box changes to **Release with known limitations**.

## Why it is built this way

- A test run only counts on the build being released. A pass on an older build says nothing about the fix.
- Closure is refused with every missing item listed, so the conversation is about evidence and not about status.
- S1 and S2 issues cannot be accepted as known limitations, and a limitation needs a containment first.
- The verdict is calculated from the issues and cannot be typed in.

## Technical details

- Python 3.11 and FastAPI (`/docs`). The rules are plain functions in `src/swquality/rules.py`. The page is HTML and JavaScript with no build step.
- Data is held in memory, shared by all visitors, and returns to the sample on restart or reset.
- Tests (pytest) cover the older-build refusal, the path above, a run outside limits, the severity rule and input checks.
- Not included: sign-in, storage, links to a real issue tracker, test bench or vehicle logs.

```sh
docker build -t vehicle-software-issue-closure . && docker run -p 8080:8080 vehicle-software-issue-closure
```
