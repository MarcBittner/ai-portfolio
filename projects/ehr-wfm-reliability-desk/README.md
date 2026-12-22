# ehr-wfm-reliability-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ehr-wfm-reliability-desk-demo.tanglement.dev

![service levels for medication pass, resident chart, shift clock-in and scheduling](docs/screenshot.png)

Senior living communities run their shifts on two kinds of software: health records, and workforce tools. When medication pass slows down or an order is lost, caregivers feel it first. This desk shows which service needs a person now, walks the on-call review, rehearses getting medication orders back, and tracks operations work moving from product teams to a reliability team. The residents, communities and traffic are invented.

## Try it

1. Press **Reset sample data**, then open **Service levels**. Medication pass is marked **Page**, resident chart **Ticket**, and each card says why.
2. Press **Page on-call**, then **Acknowledge as SRE on call**. Fill in **Resident impact** (name Harold Quimby in it), **Root cause**, **Action item**, **Action owner** and **Due date**, and press **Publish review and close**. The saved review shows `[resident]` in place of the name.
3. Open **Recovery drill** and press **1. Run a bad release**. Orders drop from 24 to 12 and the noon doses read 0 mg.
4. Press **2. Restore to just before it**. A copy is rebuilt and checked against the checksum taken before the release. Press **3. Swap restored orders in**.
5. Open **Ops handover**. On **Restart the payroll export job** press **Move to SRE**. It is refused. Tick **access** and press it again.

## Why it is built this way

- A page needs a fast burn over one hour that is still happening over five minutes. A spike that has already stopped wakes nobody.
- The restore goes into a separate table and is compared by row count and checksum before anything live changes.
- Review text is scrubbed of resident names, record numbers, dates and contact details before it is stored, because reviews get shared widely.
- A task moves to the reliability team only with a runbook, an alert and access. Otherwise the pager moves and the knowledge does not.

## Technical details

- C# on ASP.NET Core 8 (minimal API), Npgsql, PostgreSQL 15. React 18 and TypeScript, built with Vite.
- Burn-rate thresholds (14.4 and 6) follow the multiwindow rules in the Google SRE Workbook.
- The restore replays row images that a database trigger writes to a change journal. It shows the check, not managed point-in-time recovery, and the measured time on 24 rows says nothing about a large database.
- [infra/main.tf](infra/main.tf) is Terraform for AWS ECS Fargate, with the same page and ticket windows as CloudWatch composite alarms. It passes `terraform validate` and has never been applied.
- Tests: xUnit for burn rates, scrubbing and the API against a real PostgreSQL; Vitest for the screen's arithmetic. Both run in CI.
- One Docker image with its own PostgreSQL, or set `DATABASE_URL`. Data resets on restart, and visitors share it.
- Not included: sign-in, a real telemetry feed, a paging provider, and HIPAA controls such as access audit and encryption.

```sh
docker build -t reliability-desk . && docker run -p 8080:8080 reliability-desk
```
