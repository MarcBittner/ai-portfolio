# catalog-request-workbench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://catalog-request-workbench-demo.tanglement.dev

![access request form, the scripts that ran and a failed provisioning request](docs/screenshot.png)

An agency platform team gets two complaints: the access request process needs a new approval rule, and a report on it is slow. This is that catalog request, written the way it would be in ServiceNow: Client Scripts, Business Rules, a Script Include, ACLs and a workflow activity. The scripts run on a small stand-in for the platform, not on a ServiceNow instance. All people, systems and requests are invented.

## Try it

1. On **Portal request**, set **Release** to **1.1** and **Access level** to **Privileged (administrator)**. The **Administrator tasks** field appears. Fill it in and press **Submit request**: three approvals are listed and **Scripts that ran** names two business rules. Press **Approve** while still signed in as Dana Reyes: the access rule refuses.
2. Tick **Identity service is down**. Under **Signed in as** choose Marcus Lee, then Elena Ortiz, then Sam Whitfield, pressing **Approve** each time. The request shows **fulfilment failed** and one incident is raised.
3. Untick the box, sign in as Jordan Kim and press **Retry provisioning**. The request closes and access is granted once.
4. Open **Requested change** and press **Run acceptance checks**. Release 1.0 passes 4 of 6 and release 1.1 passes all 6.
5. Open **Slow report**, choose **20,000** and press **Run both scripts**. Both give the same report, with 15,001 queries before and 2 after. **Scripts and standards** checks any script you paste; **Load a poor example** shows what it catches.

## Why it is built this way

- The approval chain lives in one Script Include, so the requested change touches one file and both releases can be tested side by side.
- ACL scripts decide who can read and approve on the server. Hiding a button would not stop a request sent another way.
- Provisioning is keyed on the request number. A retry after an outage cannot grant the same access twice.
- The report fix counts in the database with `GlideAggregate` instead of looking up each row, and the query count shows why.

## Technical details

- JavaScript. The scripts in `app/` are ES5 in the shape ServiceNow expects. Node 22 serves them and one plain HTML page, with no packages to install.
- `src/platform.js` implements the parts of `GlideRecord`, `GlideAggregate` and `Class.create` the scripts call, over in-memory tables. Scripts run in a Node `vm` context. The two Client Scripts run in the browser against a small `g_form`.
- The standards check is a text scan for five patterns: queries in loops, `current.update()`, hard-coded ids, client-side `GlideRecord` and `gs.sleep`. It is not a parser.
- Timings on the report come from the in-memory stand-in. Query and row counts are the figures that carry over.
- Tests cover the approval chain, access rules, outage and retry, both releases, the report and the standards check.
- Not included: a ServiceNow instance, update sets, sign-in (the user picker stands in for it) and saved data. Data resets on restart.

```sh
docker build -t catalog-request-workbench . && docker run -p 8080:8080 catalog-request-workbench
```
