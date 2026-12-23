# Security exception approval hub

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://security-exception-approval-hub-demo.tanglement.dev

![A security analyst's view: a new request form beside the list of security requests, with approve and reject buttons](docs/screenshot.png)

A security team gets policy exceptions, access requests and incident reports by email and chat, then loses track of who approved what. This demo puts them in one SharePoint-style list: a flow sends each one to the right approver, people see only what their role allows, and failed steps are shown and can be run again. All data is invented. It runs on its own and is not connected to Microsoft 365.

## Try it

1. With **Signed in as** set to **Maya (engineer)**, press **Fill an example**, then **Submit request**. A new row SEC-1011 appears, marked **High risk** and **Waiting for analyst**.
2. Set **Signed in as** to **Priya (security analyst)** and press **Approve** on SEC-1011. It now says **Waiting for CISO**. Set **Signed in as** to **Lena (CISO)** and press **Approve**. It says **Approved**.
3. Sign in as Priya, open **Flow runs** and tick **Ticketing system is down**. Sign in as Maya, open **Requests**, press **Fill an example** and **Submit request**. SEC-1012 says **Needs attention**.
4. Sign in as Priya and open **Flow runs**. The Security channel alert names SEC-1012. Untick **Ticketing system is down** and press **Resubmit**. A new run succeeds, and its ticket step says the justification was held back.
5. Sign in as **Sam (finance lead)** and open **Dashboard**. The numbers cover only finance requests. Open **Requests** and press a request ID: the justification is hidden.

## Why it is built this way

- **Permissions are checked on the server.** The list a person receives is already trimmed, so hiding a button is never the only protection. Nobody can approve their own request.
- **Sensitive text stays inside.** The ticketing system gets the justification only when the data is Internal.
- **Failures are loud and safe to rerun.** A failed run raises an alert, and the ticket is keyed on the request ID, so running it again does not create a second one.
- **The flow and lists are written down as data.** Anyone can read the steps and columns (**Flow definition** and **List schema** links) and compare them with the policy.

## Technical details

- TypeScript throughout: a Node `http` server and a React front end built with Vite. The server has no runtime packages.
- The server holds the lists, the flow steps, the role rules and the dashboard measures in memory. Data resets on restart, and visitors share it.
- The pieces stand in for SharePoint lists, a Power Automate flow and a Power BI report. The DAX next to each dashboard number shows how the report measure would be written; the demo computes the number in TypeScript.
- Tests (Vitest) cover the approval steps, escalation, the own-request rule, what each role can read, the data rule, rerunning a failed flow and the HTTP errors.
- Not included: real sign-in (you pick who to act as), a database, and packages that import into a Microsoft 365 tenant.

```sh
docker build -t security-exception-approval-hub . && docker run -p 8080:8080 security-exception-approval-hub
```
