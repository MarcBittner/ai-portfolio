# device-app-cloud-contract-migration-planner

![Planner](docs/screenshot.png)

A connected-machine product changes the shared workout-program format. The firmware on the machine, the phone app and the cloud services each belong to a different team and release on their own schedule, and many machines sit on old firmware for weeks. This planner takes a rollout plan and shows which sessions break, in which week, and why, so the order of releases is decided by numbers instead of a coordination meeting.

**Live:** https://device-app-cloud-contract-migration-planner.demo.tanglement.ai (an expected-value model; no real devices or users)

## What to try (about three minutes)

1. Press **Big-bang cutover**: everything flips to v2 in week 4 with no adapter. The verdict is blocked and most sessions fail, split into two root causes.
2. Tick **cloud adapter** and set **Cloud drops v1** to week 20. The cloud cause disappears, but **local_pairing_v2_writer_v1_reader** stays: a machine and a phone that talk directly cannot be fixed from the cloud.
3. Set **Firmware floor** and **App forced upgrade** to week 2 and **Cloud drops v1** to week 5. The local pairing cause shrinks and a new one appears, **cloud_contracted_v1**: v1 was dropped while old installs remained.
4. Press **Show the safe plan**: the planner searches floors, writer week and contract week and returns the earliest plan that keeps every week under 1% of sessions failing.

## Why it is built this way

- **Read-both ships first, writers second, v1 is dropped last.** The three orderings are checked separately because each fails differently.
- **The cloud adapter and the local link are different risks.** An adapter covers cloud-to-client traffic; device-to-app traffic needs the floor releases to land before any writer.
- **Failures are grouped by root cause with session counts**, the form an incident review or a design review needs.
- **Deterministic.** Adoption is modelled as expected values (assumed 22% a week of old firmware moves to the latest eligible release, 15% for the app, 88% reached by a forced firmware push, 95% by a forced app upgrade), so the same plan always gives the same answer.

## Technical details

Python 3.11, FastAPI, a single static page. `POST /api/simulate` runs a plan, `GET /api/plan` returns the searched safe plan, `GET /health`.

```bash
pip install -e ".[dev]"
uvicorn dacm.api:app --reload
pytest -q
```
