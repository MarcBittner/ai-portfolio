# shared-drive-move-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://shared-drive-move-desk-demo.tanglement.dev

![permissions plan screen](docs/screenshot.png)

A company is leaving SharePoint and Power Apps for Google Shared Drives and Apps Script. Two things go wrong in a move like that: a private folder quietly opens up to the whole team, and files are reported as moved when they are not. This desk makes someone decide about every private folder first, moves the files, checks Drive against SharePoint, and lists what is left to fix by hand. All names and data are invented.

## Try it

1. Press **Reset sample data**. On **1. Permissions plan**, three folders are outlined and nothing can move yet.
2. Under **/Staff cases** choose **Move to its own shared drive**, under **/Vendor contracts** choose **Remove the guest**, and under **/Settlement approvals** choose **Limited-access folder**. The line at the top reads "Every folder has a decision."
3. Open **2. Move and verify** and press **Run next batch** three times. The count reaches 18 of 18. The run log shows a retry, a saved checkpoint and a file that was not copied twice. The cleanup list has five items.
4. Press **Recopy** on **claim-register.xlsx** and on **leave-log.xlsx** (standing in for "it has been checked in"). Both leave the list and every copied file now matches.
5. Open **3. Power Apps to Apps Script** and press **Submit request**. It is refused for lack of a reason. Type one in **Business reason** and submit again to see the sheet row and the email. Below, each old formula sits beside the function that replaced it.

## Why it is built this way

- A shared drive gives its members every folder in it, so a folder that had fewer people in SharePoint cannot simply be copied. The script refuses to start until each one has a decision.
- Verification reads Drive again and does not trust the run log. A file that changed during the copy shows up as a size difference.
- Apps Script stops a run after 6 minutes. The move saves a checkpoint and stores the SharePoint id on each Drive file, so running it again cannot make a second copy.
- The `.gs` files the screens show are the ones that run. Small stand-ins replace Drive, Sheets, Mail and SharePoint so anyone can try it without an account.

## Technical details

- Google Apps Script (`apps-script/`): Drive API v3 advanced service, Microsoft Graph downloads, script lock, properties checkpoint, retry with backoff, time-driven trigger.
- Node 20 server with no dependencies. It loads the `.gs` files into a sandbox (`server/google.js`). The page is plain HTML and JavaScript.
- Tests (`node:test`): blocked and allowed plans, batching, retry, no duplicates, verification findings, access by decision, seven recorded form cases, the HTTP routes.
- Data is held in memory, resets on restart, and visitors share it.
- Not included: a run against a real Google Workspace or Microsoft 365 tenant, reading the inventory from SharePoint, version history, and refreshing the Graph token.

```sh
docker build -t shared-drive-move-desk . && docker run -p 8080:8080 shared-drive-move-desk
```
