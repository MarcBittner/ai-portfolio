# sandbox-refresh-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://sandbox-refresh-desk-demo.tanglement.dev

![sandbox refresh desk screen](docs/screenshot.png)

A county health department runs its case system in three copies: development, staging and production. The copies drift apart, testers get locked out after a refresh, and real patient details end up where they should not. This desk refreshes a test copy safely, says why each person cannot sign in, and holds a release until the checks pass. All names, records and systems are invented.

## Try it

1. Press **Reset sample data**, then **Refresh from production**. The refresh is refused because someone edited a validation rule by hand in staging.
2. Tick **discard hand edits** and press **Refresh from production** again. A step list appears and case names become *Test Person*.
3. Open **Sign-in problems**. Press the fix button under each cause until you read *Everyone can sign in to this sandbox.*
4. Open **Release** and press **Deploy to staging**. Choose **R. Okafor** as **Approver** to see the author refused, then choose **D. Alvarez** and press **Approve and deploy to production**.
5. Open **Evidence** and press **Download evidence.csv**.

## Why it is built this way

- A refresh stops if it would overwrite work that exists only in the sandbox, because losing a hand fix silently is worse than a delay.
- Masking is checked after it runs. If any production name, birth date or phone number is left, the refresh stops.
- A sign-in fix grants only what the job needs, even when the request asked for administrator rights.
- Release checks are computed from the environments, so nobody can tick them by hand. The author cannot approve their own change.

## Technical details

- Python 3.11, FastAPI (`/docs`), one static page with plain JavaScript.
- `refreshdesk/ops.py` holds the refresh, sign-in, drift and release rules. The web API and the `refreshdesk` command line use the same functions.
- The example GitHub Actions workflow in `src/refreshdesk/static/release.yml` calls that command line.
- State is in memory, one copy per browser tab session, and resets on restart.
- Tests: pytest covers the rules, the API, and that the workflow's commands run.
- Not included: a connection to a real Salesforce org or AWS account, sign-in, stored history. The workflow is an example and is not run here. This is not a compliance control.

```sh
docker build -t sandbox-refresh-desk . && docker run -p 8080:8080 sandbox-refresh-desk
```
