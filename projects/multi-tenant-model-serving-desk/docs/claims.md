# Claims

- "Each version has its own contract." | src/modelserve/api.py:46 | live: v2 and v1 answers differed; tests passed
- "Input is checked before the model runs." | src/modelserve/schemas.py:1 | live: logp 99 gave 422 naming descriptors.logp
- "A transient fault is retried for that row." | src/modelserve/jobs.py:90 | live: job ended partial with 8 retries; retry left 1 failed
- "A tenant reads jobs under its own key." | src/modelserve/api.py:84 | live: tenant-beta reading tenant-alpha's job got 404
- "Run the sample batch twice as tenant-beta and the second submit is refused with status 429." | src/modelserve/tenants.py:14 | live walk: "21 rows left, 29 requested"

## Not run

- `python3 -m venv .venv` and `pip install`: this machine's python3 cannot make a venv; the same venv and install were made with uv. npm install, the vite build and pytest (9 passed) were run. The server was not started for this project; the live address was walked instead.
- Docker image and Kubernetes manifests: not built or applied.

## Pictures

Pending: main.webp and after.webp are added by a later script.

## Unsure

Nothing.
