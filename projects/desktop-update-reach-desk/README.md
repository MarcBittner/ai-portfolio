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
uploaded, shows what every installed copy will do, and plans the way out.

**Live demo: [desktop-update-reach-desk-demo.tanglement.dev](https://desktop-update-reach-desk-demo.tanglement.dev)**

The app, companies, certificates and user numbers are invented.

![Windows on hold with 0 of 539 copies updating, next to macOS on go](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/desktop-update-reach-desk/docs/screenshot.png)

## Try it

1. Read the **Windows 1.9.0** panel: **Hold**, 0 of 539 copies would update. The installer was signed after `latest.yml` was written. macOS is on **Go**.
2. Press **Write corrected latest.yml**. Now 31 copies update, and a second fault appears: 508 are **Locked out**. They only accept the company name on the old certificate.
3. Under **Way out**, clear **We can publish at a second address**. The advice becomes a 40 day wait that loses 10 copies. Set **Old certificate signs until** to a day before the release: no bridge is possible any more. Put both back.
4. Press **Load the bridge build**. Version 1.8.5, signed with the old certificate, carries all 539 copies to 1.9.0. **Release steps for this state** lists the upload order.
5. Delete `- Cuebird Inc` from **app-update.yml inside the bridge**. The rehearsal drops to 0 of 539 and says why.

## What it does

| Part | What it does |
|---|---|
| Windows and macOS panels | The verdict, each group of installed copies with the updater's log line, and six checks on the files |
| Way out | Compares three routes by copies lost and days waited, then rehearses the bridge on both builds |
| Release steps | The upload order for the state on screen, or the reasons not to publish |
| Installed copies | The list of versions in use, edited in place or as CSV |
| Open release folder | The same checks on your own `dist` folder |
| Command line | The same rules in a release job. It exits with 1 when a platform must be held |
| Electron shell | Opens a folder from disk and checks again when a build changes it |

## Why it is built this way

- **It reads the files, not a form.** The desk parses the Windows signature, its timestamp and the Mac program inside the zip, and computes each SHA-512 itself.
- **The cause is proven.** It removes the signature from the installer and hashes what is left. If that equals the hash in `latest.yml`, signing came last. If not, it says the file is another build.
- **The updater is modelled, then checked against the real one.** Tests run the real `electron-updater` 6.8.11 on the sample releases, before and after correction, and on odd feeds. Its answers must match the desk's.
- **A lockout is not treated as a wrong hash.** A hash is repaired by a new feed. A publisher name is stored inside the installed app, so only the old certificate can change it.
- **It looks one update ahead.** A build is held if its own `app-update.yml` would refuse the next one, even when every copy installs it.

![The bridge route, with copies lost and days waited](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/desktop-update-reach-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  D[dist folder or sample] --> R[File readers: feed, installer, Mac zip]
  I[Installed copies CSV] --> U[Updater rules]
  R --> U --> J[Go or hold per platform]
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

Needs Docker for the first command, Node 22 for the others.

```bash
docker build -t desktop-update-reach-desk . && docker run -d -p 8080:8080 desktop-update-reach-desk
cd web && npm ci && npm test
npm run check -- public/samples/signed-by-hand --installed installed.sample.csv --day 2026-03-16
cd ../desktop && npm ci && npm start
```

The check exits with 1 on this sample. Adding `--fix` rewrites the feed files in the folder.

## Technical details

- **Privacy:** your files are read in the browser. The server accepts no uploads and stores nothing. A reload starts again from the sample.
- **Sample files:** real NSIS installers, Authenticode signatures and signed Mac programs, made by `web/scripts/make_samples.py` with throwaway certificates. They install nothing. The notarisation ticket is a stand-in.
- **Not checked:** the chain of trust, and whether Apple accepts the ticket. The release steps ask for `Get-AuthenticodeSignature` on a real Windows machine.
- **Waiting time:** treats each week as an independent chance that a copy is opened. It is an estimate.
- **Limits:** NSIS installers and Mac zips with the generic feed layout, stable versions only. Older `electron-updater` versions can differ. The macOS bundle ID is not compared.
- **Not included:** an installer for the desk itself, automated tests for the Electron shell, and a macOS bridge plan.
