# Government region promotion check

A managed database platform is built and tested in a commercial staging environment, then has to run in a government cloud region with stricter rules. Copying the config across is not enough: some values must differ, some must not, and a few small mistakes would break the deploy or send data outside the boundary. This app compares the two and lists what must change before the release goes in.

**Live:** https://govcloud-promotion-check.demo.tanglement.ai · All data is made up. Nothing touches a real cloud.

![A first deploy blocked, with each required change listed](docs/screenshot.png)

## Try it (about 3 minutes)

1. **First deploy of the region** opens by itself: it is blocked. Each row says where, why, and what to change it to.
2. Press **Draft the note to the platform team**. A model writes the note; it is shown only if it covers every required change and invents none.
3. Press **Apply the required changes and re-check**. The verdict turns to ready.
4. Open **After a night-time hotfix** to see hand edits: a build staging never tested, certificate checks switched off, a lost alert route.
5. Open **A clean release** to see the differences that are correct.

## Why it is built this way

* **Rules decide, the model only writes.** Whether a release may go in is plain, tested code.
* **Expected differences are separate from drift.** Region, registry, ARN partition and FIPS endpoint should differ. A replica count should not.
* **Findings come with the fix**, so the same list can go back into the shared templates and stop the next release hitting it.

## Technical details

Python 3.11, FastAPI, one static page. Components in the sample: database operator, backups, Prometheus, logging, secrets store and messaging.

Rules: in-region image registry, same build as staging, `aws-us-gov` ARN partition, government region, FIPS storage endpoint, no outside URLs, TLS 1.2 or later with verification, no public access, audit log retention of 365 days, secrets read from the secret store, and nothing missing from or extra to staging. They are a demo policy modelled on common federal requirements, not a FedRAMP control mapping.

The note comes from a shared free model gateway (`LLM_GATEWAY_URL`). With no model, or an answer that misses a required change or invents one, a template is used and the page says so.

| Endpoint | Does |
| --- | --- |
| `GET /api/scenarios` | the three sample releases with their verdicts |
| `POST /api/scenarios/{id}/fix` | applies required changes to a copy and re-checks |
| `POST /api/scenarios/{id}/note` | drafts the note |
| `POST /api/compare` | compares your own `staging` and `restricted` JSON |

```bash
pip install -e '.[dev]'
pytest -q
uvicorn promotion_check.app:app --port 8080
```
