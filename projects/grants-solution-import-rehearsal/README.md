# Grants Solution Import Rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://grants-solution-import-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A Dynamics 365 release can pass in Test, import into production without an error, and still not reach the users,
because someone once edited a form or a flow in production. This app reads the solution files before the import
and shows what people will really see, what they will lose, and in which order to do the release.

**Live demo: [grants-solution-import-rehearsal-demo.tanglement.dev](https://grants-solution-import-rehearsal-demo.tanglement.dev)**

The grants solution, its row counts and its addresses are invented.

![A grants form as it was tested, next to the form production will show after the import](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grants-solution-import-rehearsal/docs/screenshot.png)

## Try it

1. The page opens on version 2.4.0.0 going into production. It says **The import will succeed, and production will still be wrong**. In the form *Award: grants officer*, the second approver was tested but will not show.
2. Tick **Overwrite customizations**. The view and the flow now get through, but the form does not, and 23 returned payments would read *On hold*. Untick it.
3. Press **Choose what loses nothing**. Production's own changes are marked for the next build. Type `25000` as the value for the second approval limit and press **Save to deployment settings**.
4. The page now says **Do not import this package yet** and lists what to add in Dev. Press **Open the rebuilt sample 2.4.1.0**. It turns green, with a release plan in order.
5. Tick **Grant Reporting 1.4 is installed too**. The import fails, because a view in that solution still uses the column the release deletes.

## What it does

| Part | What it does |
|---|---|
| Solution action | Upgrade, Stage for upgrade or Update, each with its own effect on removed columns |
| Findings | Hidden changes, lost permissions, option values with two meanings, deleted data and empty settings |
| What you tested | The form, view or flow from the release, next to production after the import |
| Your decision | Keep production's change for the next build, or let the release win |
| Release plan | Ordered steps with the Power Platform CLI commands, as a Markdown download |
| Use your own solution | Open your own zips, or edit the sample's XML |

## Why it is built this way

- **It reads the files a developer already has.** The new managed zip, the managed zip of the installed version, and an unmanaged export from production. Comparing the three shows who changed what. It does not connect to a live environment.
- **Each kind of component follows its own documented rule.** Forms merge by section, custom security roles are replaced, choice options are added up, and for views, columns and flows the top layer wins. The rules are a model of the documented behaviour, not the platform itself.
- **An option number with two meanings blocks the release while rows use it.** Test and production can both take the next free number for a new option. Rows store only the number, so the app asks for a new number in Dev.
- **A saved but unchanged flow counts as a finding.** Its unmanaged layer hides the new version even when nothing in it differs. This relies on the snapshot holding only components that have such a layer, and **There is no unmanaged layer** takes out one that was added by mistake.

![The release plan after the rebuilt package is opened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grants-solution-import-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  Z[Solution zips and settings JSON] --> R[Reader: XML and flow JSON to facts]
  R --> H[Rehearsal: three-way comparison and layering rules]
  D[Decisions and row counts] --> H
  H --> V[Findings and side by side view]
  H --> P[Release plan and settings file]
  F[FastAPI] -->|page and /health only| B[Browser runs all of the above]
```

## Stack

| Layer | Choice |
|---|---|
| Page and logic | TypeScript, React 18, Vite |
| Zip files | fflate, in the browser |
| Server | Python 3.11 and FastAPI, for the built page and `/health` |
| Tests | Vitest with jsdom, pytest |

## Run it

Needs Docker, or Node 22 and Python 3.11.

```bash
cd projects/grants-solution-import-rehearsal
docker build -t rehearsal . && docker run -p 8080:8080 rehearsal
```

```bash
cd projects/grants-solution-import-rehearsal
pip install -e ".[dev]" && pytest -q
cd web && npm ci && npm test && npm run build && cd ..
python -m uvicorn rehearsal.main:app --port 8080
```

## Technical details

- **Privacy:** solution files stay in the browser. The page is served with `connect-src 'none'`, so its scripts cannot send requests.
- **Read and compared:** columns (type, length, limits and a few more properties), choice options, main form fields, saved views, custom roles, cloud flows, environment variables and connection references. Other component types are counted and named as not compared.
- **Row counts:** a solution file has none, so they are typed in. The page shows the FetchXML query that counts them.
- **Limits:** layout changes such as field order, translations, ribbons, site maps and patches are not compared. A form that belongs to another vendor's solution is exported as differences only, so some of its base fields can look like production's own.
- **Data:** the sample is written in the layout of an exported solution and was not exported from a real environment.
- **Tests:** the layering cases were worked out by hand first.
