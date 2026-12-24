# Catalog Request Workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://catalog-request-workbench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

An agency's platform team has two complaints. The form staff use to ask for system access
needs a new approval rule, and a report on those requests is slow. This app runs the request,
the approvals, the rule change and the report, and shows which script did what.

**Live demo: [catalog-request-workbench-demo.tanglement.dev](https://catalog-request-workbench-demo.tanglement.dev)**

All people, systems and requests are invented.

![A privileged access request with the scripts that ran beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/catalog-request-workbench/docs/main.webp)

## Try it

1. On **Portal request**, set **Release** to `1.1` and **Access level** to **Privileged (administrator)**. The **Administrator tasks** field appears. Fill it in and press **Submit request**. Three approvals are lined up, and **Scripts that ran** lists the rules that fired.
2. Tick **Identity service is down**. Under **Signed in as**, become the supervisor, the system owner and the security officer in turn, and press **Approve** each time. The request ends as "fulfilment failed", with one incident.
3. Switch to the service desk user, untick the box and press **Retry provisioning**. The request is now "closed complete", with one access grant.
4. On **Requested change**, press **Run acceptance checks**. Release 1.0 passes 4 of 6 checks. Release 1.1 passes 6 of 6.
5. On **Slow report**, pick 20,000 requests and press **Run both scripts**. The report is the same, but 15,001 database queries become 2.

## Screens

| Screen | What it does |
|---|---|
| Portal request | The request form, the approvals, and the grants, calls and incidents that follow |
| Requested change | The new approval rule, checked on the old and the new release |
| Slow report | Two scripts for one report, with query counts and source side by side |
| Scripts and standards | The source of the service desk scripts, and a check for five common mistakes. The slow report script shows on **Slow report** |

## Why it is built this way

- **Approvals go to a named person, in order.** An access rule lets an approval be decided by its approver, at their turn, and not by the person who asked. Limit: you pick a user from a list, there is no sign-in. A system owner who asks for their own system gets stuck, because that step has no other approver.
- **One outage raises one incident, and the retry gives one grant.** The provisioning script looks up the request number before it adds a grant or an incident. Limit: it looks only at its own tables. If the identity service had created the access but its reply was lost, the retry would call it again.
- **A rule change runs against the old release too.** The same six checks start from fresh data on both releases, and 1.0 fails the two new ones. Limit: they prove those six cases and no others.
- **The faster report gives the same answer.** One grouped count replaces a lookup per open request. Limit: the times shown come from tables in memory, so read the query counts, not the milliseconds.
- **The request list follows a read rule.** You see a request if it is yours, if you approve it, or if you work the service desk. Limit: the table of grants, calls and incidents below it has no such rule and is shown to all users.

![Acceptance checks on release 1.0 and release 1.1 side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/catalog-request-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser form and client scripts] --> S[Node server]
  S --> I[One instance per page load]
  I --> R[Business rules, access rules, workflow]
  R --> T[(Tables in memory)]
  R --> X[Identity service stand-in]
```

## Stack

| Layer | Choice |
|---|---|
| Language | JavaScript on Node 22, with no packages to install |
| Scripts | Service desk scripts in `app/`: browser scripts run through `new Function`, the others through `node:vm` |
| Platform | A small stand-in for `GlideRecord` and `GlideAggregate` in `src/platform.js` |
| Data | Tables in memory |
| Tests | The test runner built into Node |

## Run it

Needs Node 22 or later. There is nothing to install.

```bash
cd projects/catalog-request-workbench
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** each page load gets a random session id and its own data. The server keeps up to 100 sessions, drops the oldest first, and writes nothing to disk.
- **Limits:** the past-date check runs only in the browser, so a direct call to the server can send an old end date. The standards check scans text. It misses a loop written without braces or with `forEach`.
- **Data:** the slow report builds its own table of 2,000 or 20,000 rows for each run.
- **Tests:** 7 tests cover approvals, the outage and retry, read access, both releases, the report and the standards check.
- **Not included:** a real service desk platform, a real identity service, sign-in and stored data.
