# shared-fate-finder

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://shared-fate-finder-demo.tanglement.dev

![main screen](docs/screenshot.png)

A therapy practice platform runs booking, notes, claims and payouts in one service. When an insurer answers slowly, patients can no longer book, although booking has nothing to do with insurers. This tool shows which parts go down together, names the line of code that ties them, and plans the cheapest way to separate them. It then makes that cut on a small running service and measures the difference. The service and all its data are invented.

## Try it

1. If the line at the top says **4 slices**, another visitor has made the cut: press **Reset sample data** first. Press **Break claims**. The Claims row fills from real requests. In every column fewer than half are answered in time, and the card beside the grid names the line that did it.
2. Open **Slice plan** and press **Cut into slices**. The paths move to new processes while the traffic goes on. The big number is the count of failed requests: 0.
3. Press **Break claims** again. This time Claims is red and the other five boxes are green.
4. Open **What the cut does not fix** and press **Run the migration**. Booking and Notes stop, and Find a therapist and Sign-in lose part of their requests. Press **Give the migration a time limit**, then **Run the migration** again: all six parts keep answering.
5. Open **Check your own code** and press **Read this code**. The example has two faulty lines. Paste a file of your own, or choose a zip.

**3-minute tour** walks through these steps and two more.

## Why it is built this way

- **Same totals before and after.** Both layouts have 4 processes and 20 database connections, and both sit behind the same router. Otherwise the cut would only prove that more hardware helps. The price is on the page too: a rush on one part has fewer connections to borrow.
- **Prediction and measurement stay apart.** The scan reads code, the lab sends requests. No box is coloured by a prediction. Where the two disagree the page says so: a migration on the appointments table also stops Payouts, which never uses that table.
- **The scan says what it could not follow.** It never runs the code, so a function chosen at run time is a gap. The share of calls it followed comes first, and gaps are listed. It knows the difference between a session that holds a connection and one that is already committed.
- **A build check with a baseline.** `sharedfate scan app/ --baseline sharedfate.json --fail-on new` accepts what is there and fails on one more. A check that starts with fifty old errors gets switched off.

## Technical details

- Python 3.11, FastAPI, uvicorn, SQLAlchemy 2, PostgreSQL, `ast` from the standard library. React 18 and TypeScript, built with Vite. The scanner and its command line need only Python.
- `src/sharedfate/scan` follows each route through dependencies and project functions, in statement order. `fate.py` turns findings into the map. `plan.py` scores every grouping of up to nine areas and uses a greedy search above that. `terraform.py` writes load balancer rules and container services. The Terraform for the sample passed `terraform validate` and was never applied.
- `src/sharedfate/lab` loads the code once and forks a router, a load generator, five small stand-ins for the outside world, and the workers of the sample service in `src/sharedfate/sample/clinic`. The load follows a fixed schedule, about 66 requests a second, and times count from when a request was due. It rests when nobody has looked for 90 seconds. Metrics are at `/metrics`.
- Uploads are read in a separate process with limits on time and memory. Nothing is written to disk, imported or kept.
- Tests cover 24 scanner cases, the plan search against a separate brute force, hostile uploads, each fault before and after the cut on the running lab, ten cuts and ten returns under load with no failed request, a killed process, and total memory below 480 MB. The lab tests need a PostgreSQL in `DATABASE_URL` and take about five minutes.
- Not included: middleware is listed but not read, no frameworks other than FastAPI, no Kubernetes, no autoscaling, no sign-in. The lab is four processes on one machine and does not stand for AWS.
- Design review: [docs/DESIGN.md](docs/DESIGN.md). Reviewer questions: [docs/QUESTIONS.md](docs/QUESTIONS.md).

```sh
docker build -t shared-fate-finder . && docker run -p 8080:8080 shared-fate-finder
```
