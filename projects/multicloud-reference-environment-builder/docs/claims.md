# Claims

"probe" means a script run locally against the app and its functions with FastAPI's TestClient.
"live" means the live address, driven with a headless Chromium.

## Claims

- "A model's field gets a narrow check." | src/refenv/intake.py:58 | probe with a stubbed model reply: brief "shop on port 8000", reply budget_usd 8000 was added as the budget
- "A number is looked for in the brief with commas removed, so "1,2" can pass as 12." | src/refenv/intake.py:64 | second reader: "regions 1,2" let storage_gb 12 through
- "The note's digits are checked." | src/refenv/llm.py:35 | probe: `grounded` passed a swapped number and a number written in words; tests reject an invented 999
- "A proposed fix is checked again." | src/refenv/fixes.py:57 | probe and live: unpinned tag stays listed; a brief limited to azure was moved to gcp and azure
- "Uptime is a calculation, not a measurement." | src/refenv/cost.py:66 | probe: two clouds give 99.989964 unrounded, 99.99 rounded, and meet a 99.99 target
- "You see four problems: no image tag, no resource limits, no health endpoint, and $668.44 a month against a $600 budget." | src/refenv/checks.py:41 | live: Read the brief, then Build
- "The fix keeps AWS and GCP, at $392.68 a month." | src/refenv/cost.py:94 | live: tab 4. Cost and uptime
- "The result is rounded to four decimals before comparison, so with two or more replicas, two clouds meet 99.99% although the unrounded figure is 99.98996%." | src/refenv/cost.py:80 | probe: `cost.availability` and `cost.evaluate` on a spec with 6 replicas
- "The secret check looks at variable names such as PASSWORD or TOKEN, so a variable named DB_PASSWD passes." | src/refenv/spec.py:12 | probe: env DB_PASSWD raised no secret finding
- "The brief reader takes \"no queue\" as asking for a queue." | src/refenv/intake.py:44 | probe: `by_rules("we need no queue")` gave queue true
- "a single pod's memory is not compared with the size of the node." | src/refenv/cost.py:18 | probe: 16384 MB request was sized onto 2 vCPU nodes
- "**Model errors:** some odd replies, such as an empty `choices` list or null content, cause a server error." | src/refenv/intake.py:81 | probe: both replies gave HTTP 500 on `/api/intake` and `/api/handoff`
- "the chart puts two container security settings at pod level." | src/refenv/render.py:316 | read the template and the values at src/refenv/render.py:289; not run with Helm

## Not run

- `uvicorn refenv.api:app --port 8042`: started on port 8110 instead. The other commands were run in a copy of the folder, in a virtual environment with Python 3.13.
- Terraform, Helm and Argo CD: not run on the generated files.
- Try it was run on the live address. Its model steps answered with a small fallback model.

## Pictures

Pending: docs/main.webp (Findings) and docs/after.webp (Cost and uptime).

## Unsure

- None.
