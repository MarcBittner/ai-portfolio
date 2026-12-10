# Imagery API authorization gate

![The CI gate blocking a pull request that lets one customer download another's imagery](docs/screenshot.png)

Can one customer download the satellite scenes another customer paid for, or see which site they are watching? This is a threat model for a small imagery API that runs as a CI gate: every threat names the requests that must be refused, and a pull request that lets one through fails the build.

**Live:** https://imagery-api-authz-gate.demo.tanglement.ai · all data is invented and nothing touches a real system.

## Try it (about three minutes)

1. **Run the CI gate** on "Cache scene lookups to speed up downloads". The change reads like a speed fix. The build fails: another customer can now download a licensed scene.
2. **Apply the fix and rerun.** One line returns and the build passes.
3. Pick **Add a bulk download endpoint**. It fails before any attack is sent, because a new route with no threat model entry proves nothing about who may call it.
4. Run the gate again on a failing change, then **Write the comment**. A model drafts the note to the developer; code checks it. **Show a bad draft being caught** shows one being refused.
5. **Score the gate** to compare it with a scan of the diff, and **Threat model it** on a design note that has no code yet.

## Why it is built this way

- A threat model kept in a document goes stale. One written as requests fails loudly the day the code stops matching it.
- Every route also lists requests that must keep working, so a fix cannot pass by refusing everyone.
- The model writes and suggests. Only the requests decide whether a build passes.

## Technical details

- Python 3.11, FastAPI, one static page. No database.
- `src/imgauthz/service.py` is the API, `threats.py` the threat model and its requests, `pulls.py` six sample changes (four unsafe, two safe), `gate.py` the runner.
- Run it as CI would: `python -m imgauthz.gate` exits 0 on the main branch; `python -m imgauthz.gate --pr cached-download` exits 1. `ci/authz-gate.yml` is a sample workflow.
- Covered: object-level and function-level authorization, mass assignment, server-side request forgery, missing threat model on a new route. Not covered: authentication itself, rate limits, or anything the threat model does not name.
- Model calls go through the shared LLM gateway (`LLM_GATEWAY_URL`). Without it, or if a draft fails the checks, a template or the keyword rules are used and the page says so.
- Local: `pip install -e .[dev] && pytest -q && uvicorn imgauthz.api:app --app-dir src --port 8080`.
