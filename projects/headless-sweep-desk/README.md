# Headless sweep desk

Runs every variant of a parametric design with nobody at the keyboard and shows where it can run, how
long it takes, what it costs and what failed.

- A queue with licence seats, a memory and time limit per job, and retries: out of memory is retried with
  twice the memory, an interrupted node is retried, a shape that cannot exist is not.
- A second run does only the variants that did not succeed.
- An export-controlled study is refused on a commercial cloud.
- A Kubernetes indexed Job, a Slurm array script or a workstation shell script for the same study.

The data is made up. Geometry numbers come from invented formulas; run times, interruptions and prices
are simulated. The job files use placeholder image and command names and the app submits nothing.

**Live demo: [headless-sweep-desk.demo.tanglement.ai](https://headless-sweep-desk.demo.tanglement.ai)**

## Try it

1. Press **Start guided tour**.
2. Set retries to 0 and run: memory and interruption failures stay. Set retries to 3 and press
   **Run only what did not succeed**.
3. Set data class to export-controlled and the place to cloud.

## API

`POST /api/sweep` with `{"study": {...}, "previous": []}`, `GET /health`. A wrong value returns 422 and a
`detail` that starts with the field name.

## Run it

```bash
pip install -e ".[dev]"
ruff check src tests && pytest -q
PYTHONPATH=src uvicorn sweep.api:app
```
