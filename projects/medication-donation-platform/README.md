# medication-donation-platform

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://medication-donation-platform-demo.tanglement.dev

![donation intake queue with screening results](docs/screenshot.png)

Health systems have unused medicine that could reach patients who cannot afford it, but offering it usually means a long email thread. This platform takes each offer as a form, checks every line against the destination state's rules, holds it for a pharmacist and keeps patient details out of storage. All health systems, medicines and messages are invented, and the state rules are illustrative, not legal advice.

## Try it

1. Press **Reset demo data**, then **Screen all intake donations**. Each line shows pass, quarantine or reject and the rule that failed, such as a short shelf life or a state that refuses interstate transfers.
2. Press **Reload sample lines**, then **Submit donation**. A fifth offer joins the intake queue; press **Screen now** on it.
3. In **3. Pharmacist recertification**, choose the **technician** role and press **Approve**: refused with `role_required`. Choose **pharmacist** and approve again; the units become available.
4. Search the SKU list for `Metformin`, then press **Run partner sync**. The logistics message is rejected for a missing `temperatureC` field, and each card shows which patient fields were masked.
5. Press **Verify hash chain** to check that the audit trail is intact.

## Why it is built this way

- Rules are data. One evaluator serves seeded donations, new submissions and the rule explorer, and screening unchanged input records nothing new.
- A reject beats a quarantine, and a rule-rejected line stays locked even for a pharmacist.
- Patient details are masked before storage, not after, and the masked copy is checked for leftovers.
- Each audit event carries the hash of the previous one, so a changed event is found.

## Technical details

- Django 5 with plain views and JSON responses, React 18 and TypeScript bundled with esbuild, gunicorn, one container.
- PostgreSQL is used when `DATABASE_URL` is set, which is how CI runs the tests. The live demo uses SQLite and resets on restart. Visitors share its data.
- Tests cover the state rules, screening, expiry windows, the audit chain, the partner messages and the API.
- Not included: sign-in (the role is picked on screen), real partner connections, cloud infrastructure code, a verified 50-state rule set.

```sh
docker build -t medication-donation-platform . && docker run -p 8080:8080 medication-donation-platform
```
