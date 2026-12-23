# service-request-automation-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://service-request-automation-desk-demo.tanglement.dev

![service request automation screen](docs/screenshot.png)

A health system service desk spends hours on the same requests, such as getting a new nurse into patient records. This demo ranks which request to automate, runs it as a self-service form with approvals, and shows what happens when a connected system fails. All data is invented.

## Try it

1. Press **Reset sample data**. **System access for new or moved staff** is ranked first. Press **Vote** on another row to watch its score rise.
2. Under **Request system access**, keep the filled-in values and press **Submit request**. Under **Flow runs**, the new request is waiting for two approvals because it touches patient records.
3. Press **Approve as supervisor**, then **Approve as security officer**. The account call answers 504 after saving, is retried with the same key, and the card reads **Closed complete** with one account.
4. Set **Identity service behaviour** to **Down**, press **Submit request** and approve twice. After three tries the card reads **Needs attention** and names the likely cause.
5. Press **Replay after service is restored**. The request closes, still with one account.

## Why it is built this way

- **Rank before building.** The score uses hours spent, reopen rate, staff votes and build effort, so the backlog follows service data and feedback.
- **One key for each step of a request.** A retry or replay cannot create a second account.
- **Retry only what can recover.** Timeouts and server errors are retried three times; then a person gets the cause and a replay button.
- **Rules live in Script Includes.** Approval routing, scoring and failure triage are written the way ServiceNow holds server code, and the app runs those same files.

## Technical details

- **Stack:** JavaScript on Node.js, no packages to install. A plain web page over a JSON API.
- **Layout:** `servicenow/` holds two Script Includes. `src/app.js` is the flow and the REST calls, including stand-ins for the identity service and asset database that are called over HTTP. `public/` is the page.
- **Pipeline:** `.gitlab-ci.yml` defines check, test, security scan and image build stages for GitLab. This repository's own tests run on GitHub Actions, so the GitLab file is not run here.
- **Tests:** ranking, approval order, the saved-but-timed-out reply, outage and replay, automatic retry and bad input.
- **Not included:** a ServiceNow instance, Flow Designer or Integration Hub exports, sign-in, and storage. Data is held in memory, shared by all visitors and cleared on restart.

Run it:

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio && cd ai-portfolio/projects/service-request-automation-desk && npm test && PORT=8080 npm start
```
