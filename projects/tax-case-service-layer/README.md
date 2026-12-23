# tax-case-service-layer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://tax-case-service-layer-demo.tanglement.dev

![case service screen](docs/screenshot.png)

A tax resolution firm works each client's case across a CRM, a phone system and an older case system. If the rules sit in browser scripts, two people can overwrite each other, a repeated call gets logged twice and a case can move forward without a signed authorization. This demo puts those rules in one C# service and shows every request and answer. All names and data are invented.

## Try it

1. Press **Reset sample data**. Click **CRM-1001** (Marisol Vega) and press **Advance stage**. The service answers 422: no signed Form 2848 yet. Press **Record signed Form 2848**, then **Advance stage** again. The case moves to *Investigation*.
2. Press **Save with an old copy**. The service answers 412, because the case changed after that copy was read.
3. Press **Send call event twice**. The first answer is 201, the second is 200 and replayed. **Activities** shows one phone call.
4. Set **Legacy system** to *flaky* and press **Reload case**: the third attempt succeeds. Set it to *down* and press **Reload case**: the case still opens, without the old system's data.
5. Set **Acting as** to *Manager Chen*. Click **CRM-1001**, set **Notification service** to *fails twice* and press **Assign**. Under **Notifications** the message goes from pending to delivered on attempt 3. **Audit trail** lists what you did, including the refused steps.

## Why it is built this way

- The browser holds no rules. Stage order, required forms and permissions are checked in the service, and all broken rules come back together.
- Every change states the version it was based on (`If-Match`). A stale one is refused, so nobody overwrites a colleague without knowing.
- Repeats are safe. A note carries an `Idempotency-Key` and a call carries its own call id, so retries do not create a second record.
- A notification is queued in the same database transaction as the assignment. It cannot be lost between the two, and after four failures it waits for a manager to redeliver it.

## Technical details

- C# and ASP.NET Core 8 minimal API under `/api/v1`, with SQL over SQLite. Static HTML and JavaScript front end.
- Errors are `application/problem+json` with a code, a list of broken rules and a trace id.
- Each case has a new CRM id and keeps its legacy `CaseID`. Either one finds it.
- The audit table rejects updates and deletes, apart from a full demo reset.
- Tests: xUnit against the running API, covering rules, stale versions, parallel retries, permissions, legacy retries and notification dead-lettering. They run in CI.
- Simulated: sign-in (an `X-User` header), the legacy system, the notification provider and the phone system. Faults are switched on per request.
- Not included: Entra ID, Dynamics or Dataverse connections, a message broker, schema migrations. Data is shared by visitors and resets on restart.

```sh
docker build -t tax-case-service-layer . && docker run -p 8080:8080 tax-case-service-layer
```
