# Shared drive move desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://shared-drive-move-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Node 20](https://img.shields.io/badge/Node-20-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Moving a team's files from SharePoint to a shared drive can show private folders to people who
could not open them before. This desk finds those folders first, makes a person decide, moves the
files in batches, then checks what arrived. It also rebuilds an old request form.

**Live demo: [shared-drive-move-desk-demo.tanglement.dev](https://shared-drive-move-desk-demo.tanglement.dev)**

The company, people, files and form answers are invented.

![The permissions plan, with folders that need a decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-drive-move-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Open **2. Move and verify** and press **Run next batch**. It refuses, and names 3 folders that need a decision.
2. Open **1. Permissions plan**. Choose `Move to its own shared drive` for `/Staff cases`, `Remove the guest` for `/Vendor contracts` and `Limited-access folder` for `/Settlement approvals`.
3. Go back and press **Run next batch** three times. The items are done, and the **Cleanup list** shows 5 things to fix.
4. On that list, press **Recopy** next to `claim-register.xlsx` and `leave-log.xlsx`. Both now match.
5. Open **3. Power Apps to Apps Script** and press **Submit request**. It asks for a reason. Fill in **Business reason** and submit again: it goes to the finance director.

## Screens

| Screen | What it does |
|---|---|
| Permissions plan | The site and each folder with its own access list: old and new access, and a choice where people would gain access |
| Move and verify | Runs the move in batches, lists what is missing or wrong, and shows the log |
| Power Apps to Apps Script | The rebuilt purchase form, and its answers next to those of the old one |

## Why it is built this way

- **A folder that would open up blocks the move.** The script compares the folder with the site and looks for outside guests. It looks at folders, not at access set on single files, and a folder that is both narrower and shared with a guest is only asked the first question.
- **A batch can stop and carry on.** It saves its place after each item, and the copy carries the id of the original, so a second try skips it. This was run against a stand-in for the drive, not a real account.
- **The check reads the drive, not the log.** It compares size, checksum and access with the inventory, and lists what differs. A file changed at the source after the inventory was taken is missed until the inventory is taken again, and an item marked as done by hand is not checked.
- **The new form answers as the old one did.** Recorded answers of the old form are run through the new rules on the page. It proves the 7 recorded cases, and a rule that none of them touches could still differ.

![The move after three batches, with the cleanup list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/shared-drive-move-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  I[SharePoint inventory] --> P[Permissions plan]
  P -->|undecided folder| H[Person decides]
  H --> P
  P --> M[Batch copy with a saved place]
  M --> D[Shared drive stand-in]
  D --> V[Check against the inventory]
  I --> V
  V --> C[Cleanup list]
```

## Stack

| Layer | Choice |
|---|---|
| Move and form | JavaScript for Apps Script, in the `.gs` files under `apps-script` |
| Server | Node 20 with no packages. It loads the same `.gs` files into a sandbox |
| Screen | HTML, CSS and JavaScript, no framework |
| Tests | `node --test` |

## Run it

Needs Node 18 or later. Nothing to install. The page opens on port 8080.

```bash
npm test
npm start
```

## Technical details

- **Privacy:** no sign-in and no real account. Visitors share one copy of the sample move.
- **Batches:** the script stops itself after 5 minutes, because the platform ends a run at 6. Time is simulated here.
- **Retries:** busy or failing answers are tried up to 5 times, with a longer wait each time.
- **Pages without an equivalent:** site pages and notebooks are listed for a person to rebuild.
- **Form:** a text that starts like a formula is stored as text in the sheet.
- **Tests:** 9 tests cover the plan, the batches, the check, the access choices and the form.
- **Not included:** a run on a real account, setup of access rights for the script, and a test of the time triggers in `Triggers.gs`.
