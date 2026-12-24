# Desktop Update Reach Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://desktop-update-reach-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Electron 45](https://img.shields.io/badge/Electron-45-47848F?logo=electron&logoColor=white)](https://www.electronjs.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small team ships a desktop app for Windows and macOS, partly by hand. One wrong step and installed
copies refuse the update, some of them for good. This desk opens the release folder before it is
uploaded, shows which installed copies would update, and plans the way out for the rest.

**Live demo: [desktop-update-reach-desk-demo.tanglement.dev](https://desktop-update-reach-desk-demo.tanglement.dev)**

The app, companies, certificates and user numbers are invented.

![Windows on hold with 0 of 539 copies updating, next to macOS on go](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/desktop-update-reach-desk/docs/screenshot.png)

## Try it

1. Read the **Windows** 1.9.0 panel: **Hold**, 0 of 539 copies would update. The installer was signed after `latest.yml` was written. macOS is on **Go**.
2. Press **Write corrected** latest.yml. Now 31 copies update, but 508 are **Locked out**. They only accept the company name on the old certificate.
3. Press **See the way out**. Clear **We can publish at a second address**. The advice becomes a 40 day wait that loses 10 copies. Set **Old certificate signs until** to a day before the release: no bridge is possible now, and the Windows panel says **Go without** 508. Put both back.
4. Press **Load the bridge build**. Version 1.8.5, signed with the old certificate, carries all 539 copies to 1.9.0. **Release steps for this state** lists the upload order.
5. Delete `- Cuebird Inc` from **app-update.yml inside the bridge**. The rehearsal drops to 0 of 539 and says where the copies stop.

## What it does

| Part | What it does |
|---|---|
| Windows and macOS panels | The verdict, what each group of copies does, and six checks on the files |
| Way out | Compares three routes by copies lost and days waited, then rehearses the bridge |
| Release steps | The upload order for the state on screen, or the reasons not to publish. Copy or save it |
| Installed copies | The list of versions in use, edited in place or as CSV |
| Open release folder | The same checks on your own `dist` folder |
| Command line | The same rules in a release job. It exits with 1 when a platform must be held |
| Electron shell | Opens a folder from disk and checks again when a build changes it |

## Why it is built this way

- **It reads the files, not a form.** It parses the Windows signature, its timestamp and the Mac program inside the zip, and computes each SHA-512 itself. It cannot check the chain of trust.
- **It shows why the hash is wrong.** It removes the signature from the installer and hashes what is left. If that equals the hash in `latest.yml`, signing came last. If not, it calls the file another build, whatever changed it.
- **The updater is modelled, then checked against the real one.** Tests run `electron-updater` 6.8.11 on the samples and on odd feeds, and its answers must match the desk's. Windows' own signature check is a stand-in in those tests.
- **A lockout is not treated as a wrong hash.** A new feed repairs a hash. The publisher name sits inside the installed app, so only a file signed with the old certificate changes it. Once that certificate has ended, the desk can only say whom to write to.
- **It looks one update ahead.** A Windows build is held if its own `app-update.yml` would refuse the next one. Without the `win-unpacked` folder it can only warn.

![The bridge route, with copies lost and days waited](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/desktop-update-reach-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  D[dist folder or sample] --> R[File readers: feed, installer, Mac zip]
  I[Installed copies CSV] --> U[Updater rules]
  R --> U --> J[Verdict per platform]
  J --> B[Bridge plan and rehearsal] --> S[Release steps]
  U -. tests compare .- E[electron-updater]
  F[FastAPI] -->|page and samples only| W[Browser]
  W --- R
```

The screen, the command line and the Electron shell share `web/src/core`.

## Stack

| Layer | Choice |
|---|---|
| Core and screen | TypeScript, React 19, Vite, `js-yaml`, `semver` |
| Desktop shell | Electron 45, esbuild |
| Server | Python 3.11, FastAPI, serves files and `/health` |
| Tests | Vitest, `electron-updater`, pytest |

## Run it

Needs Docker, then Node 22.

```bash
docker build -t desktop-update-reach-desk . && docker run -d -p 8080:8080 desktop-update-reach-desk
cd web && npm ci && npm test
npm run check -- public/samples/signed-by-hand --installed installed.sample.csv --day 2026-03-16
cd ../desktop && npm ci && npm start
```

The check exits with 1 on this sample. `--fix` rewrites the feed files.

## Technical details

- **Privacy:** your files are read in the browser. The server accepts no uploads and stores nothing. A reload brings back the sample.
- **Sample files:** real NSIS installers and signed Mac programs from `web/scripts/make_samples.py`. They install nothing. The Apple ticket is a stand-in.
- **Not checked:** whether Apple accepts the ticket, and the chain of trust. Run `Get-AuthenticodeSignature` on Windows for that.
- **Waiting time:** an estimate from the weekly opening rate.
- **Limits:** NSIS installers and Mac zips with the generic feed layout, stable versions only. Older `electron-updater` versions can differ. The macOS bundle ID is not compared.
- **Not included:** an installer for the desk itself, automated tests for the Electron shell, and a macOS bridge plan.
