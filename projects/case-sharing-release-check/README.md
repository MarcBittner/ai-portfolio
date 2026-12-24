# Case sharing release check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://case-sharing-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Lightning Web Components](https://img.shields.io/badge/Lightning_Web_Components-00A1E0)](https://lwc.dev/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A small change to who can see a case can show personal data to the wrong person. This app is for the
engineer who releases that change. It reads the Salesforce source files, then lists who gains or loses
each case before anything goes to production.

**Live demo: [case-sharing-release-check-demo.tanglement.dev](https://case-sharing-release-check-demo.tanglement.dev)**

The agency, people and cases are invented.

![A blocked work item with its failed check and the two cases a portal user would gain](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/case-sharing-release-check/docs/release.webp)

## Try it

1. Open the page. Work item **WI-219 Let state liaisons follow escalations** is selected and reads
   **BLOCKED**: the portal user Terry Wells would gain case 00001044, which holds personal data.
2. Press **Try the narrower rule**. The proposed sharing rule gets a second criterion on
   `Contains_PII__c`, the result turns to **READY**, and only case 00001043 is gained.
3. Press **WI-224 Fix the monthly report that shows no cases**. Two checks block it: a permission set
   adds View All on Case, and an Apex class changes to `without sharing`.
4. Press **WI-212 Let adjudicators pick up new intake**. It reads **READY**. In the file box, change
   `<value>false</value>` to `<value>true</value>` and press **Run release check**. It now reads
   **NEEDS REVIEW**.
5. Press **Who can see a case**, then the **Sees** cell for Marcus Lee and case 00001041. The reason
   is the role hierarchy.

## Screens

| Screen | What it does |
|---|---|
| Release check | Pick a work item, read the result, each check and the access that changes. Edit the proposed files, run again, download the release evidence |
| Who can see a case | A grid of people and cases as production stands. Select a cell for the reasons |

## Why it is built this way

- **The answer comes from the source files.** Roles, permission sets, sharing rules, the Case default
  and Apex classes are read in Salesforce source format. The limit: this is a model of Case read
  access, not the platform, so confirm the result in a sandbox.
- **A sharing rule it cannot model stops the check.** A `booleanFilter`, a guest rule, an unknown
  operation or an unknown share target returns an error that names the file. The limit: other settings
  outside what it reads, such as field permissions, are skipped.
- **The role hierarchy counts.** A staff member with Read on Case who sits above a person with access gets it too. The limit:
  portal role hierarchies are not modelled.
- **The result leaves a record.** The download lists the files, each check with its NIST 800-53
  control identifier, who gains or loses, and how to back out. The limit: the identifier is for filing
  and is not a compliance finding.

![Grid of people and cases, with the reason one person can see one case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/case-sharing-release-check/docs/access.webp)

## Architecture

```mermaid
flowchart LR
  S["Production source files"] --> P["metadata.js: parse"]
  C["Proposed files"] --> P
  P --> A["access.js: who can read each case, today and after"]
  D["data.json: people and cases"] --> A
  A --> R["release.js: compare and check"]
  R --> E["evidence.js: release record"]
  R --> U["Lightning Web Components page"]
```

## Stack

| Part | Used for |
|---|---|
| Lightning Web Components (open source `lwc`) | The page, compiled with Rollup |
| Node `http` | The API and static files |
| `fast-xml-parser` | Reading the metadata XML |
| `node:test` | Tests for the engine and API |
| Apex and metadata XML | The sample org under `org/` |

## Run it

Needs Node 22 or newer.

```bash
cd projects/case-sharing-release-check
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Access rules modelled:** object Read, View All on Case, Modify All on Case, View All Data, record
  owner, Case org-wide defaults for staff and portal users, criteria and owner sharing rules to a role
  or a role with its subordinates, and the role hierarchy.
- **Not modelled:** manual and Apex managed sharing, case teams, queues, public groups, territories,
  restriction rules, profiles, permission set groups and field level security. Write access is not
  checked.
- **Apex:** the check reads the sharing keyword on the class declaration and looks for a `FROM Case`
  query. It does not run the code.
- **Checks:** three kinds of new access block the release (portal access to personal data, a sharing
  bypass, a looser org-wide default), as does a changed Apex class that reads Case without enforced
  sharing. New staff access to personal data and any lost access ask for review.
- **Privacy:** edits are sent to the server, checked and discarded. Do not paste real org files.
  Requests over 100 KB are refused.
- **Data:** eight people and six cases in `org/data.json`.
- **Not included:** a connection to a Salesforce org, deployment through DevOps Center, sign-in and an
  accessibility audit.
